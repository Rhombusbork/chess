#!/usr/bin/env python3
"""엔진이 엔드게임에서 사람처럼 두는지 평가한다.

collect : Lichess 월간 공개 DB를 스트리밍으로 읽어 엔드게임 포지션과 사람이 둔 수를 모은다.
          (양쪽 레이팅 RMIN~RMAX, 남은 시간 MIN_CLOCK초 이상인 수만)
evaluate: 엔진마다 사람 수 일치율, 테이블베이스(7기물 이하) 기준 실수율을 사람과 비교한다.

사용법:
  .venv/bin/python scripts/human_eval.py collect [--tb 400 --big 400]
  .venv/bin/python scripts/human_eval.py evaluate
"""
import argparse
import io
import json
import random
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import chess
import chess.engine
import chess.pgn

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / ".cache" / "human_endgames.jsonl"
TB_CACHE = ROOT / ".cache" / "tablebase.json"
SF = ROOT / ".cache/stockfish/stockfish/stockfish-linux-x86-64-universal"
DB_URL = "https://database.lichess.org/standard/lichess_db_standard_rated_2026-10.pgn.zst"
RMIN, RMAX = 1800, 2200
MIN_CLOCK = 20
UA = {"User-Agent": "repertoire-trainer-research/0.1"}

CLK = re.compile(r"\[%clk (\d+):(\d+):(\d+)\]")


def piece_count(b: chess.Board) -> int:
    return chess.popcount(b.occupied)


def collect(n_tb: int, n_big: int, seed: int = 1):
    import zstandard
    random.seed(seed)
    req = urllib.request.Request(DB_URL, headers=UA)
    resp = urllib.request.urlopen(req, timeout=60)
    text = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(resp), encoding="utf-8", errors="replace")
    tb, big = [], []
    games = used = 0
    while len(tb) < n_tb or len(big) < n_big:
        game = chess.pgn.read_game(text)
        if game is None:
            break
        games += 1
        h = game.headers
        try:
            we, be = int(h.get("WhiteElo", 0)), int(h.get("BlackElo", 0))
        except ValueError:
            continue
        if not (RMIN <= we <= RMAX and RMIN <= be <= RMAX):
            continue
        if "Bullet" in h.get("Event", "") or "Correspondence" in h.get("Event", ""):
            continue
        board = game.board()
        cand_tb, cand_big = [], []
        for node in game.mainline():
            mover_board = board.copy()
            m = CLK.search(node.comment or "")
            clock = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) if m else None
            n = piece_count(mover_board)
            if clock is not None and clock >= MIN_CLOCK and not mover_board.is_game_over():
                rec = {"fen": mover_board.fen(), "human": node.move.uci(), "pieces": n,
                       "elo": we if mover_board.turn else be, "event": h.get("Event", ""), "clock": clock}
                if 3 <= n <= 7:
                    cand_tb.append(rec)
                elif 8 <= n <= 12 and not mover_board.pieces(chess.QUEEN, chess.WHITE) | mover_board.pieces(chess.QUEEN, chess.BLACK):
                    cand_big.append(rec)
            board.push(node.move)
        # 한 대국에서 최대 2개씩 (다양성)
        for pool, cands, n_max in ((tb, cand_tb, n_tb), (big, cand_big, n_big)):
            if cands and len(pool) < n_max:
                pool.extend(random.sample(cands, min(2, len(cands), n_max - len(pool))))
                used += 1
        if games % 5000 == 0:
            print(f"  대국 {games:,} / 사용 {used:,} / 7기물 이하 {len(tb)} / 8~12기물 {len(big)}", file=sys.stderr)
    resp.close()
    DATA.parent.mkdir(exist_ok=True)
    with DATA.open("w") as f:
        for r in tb + big:
            f.write(json.dumps(r) + "\n")
    print(f"완료: 대국 {games:,}판 읽음, 포지션 {len(tb)} (≤7기물) + {len(big)} (8~12기물) → {DATA}")


# ---------- 테이블베이스 ----------
_tb = json.loads(TB_CACHE.read_text()) if TB_CACHE.exists() else {}
_tb_new = 0


def save_tb():
    """테이블베이스 캐시를 저장한다 (원자적 교체)."""
    tmp = TB_CACHE.with_suffix(".tmp")
    tmp.write_text(json.dumps(_tb))
    tmp.replace(TB_CACHE)


import atexit  # noqa: E402
atexit.register(lambda: _tb_new and save_tb())
RANK = {"win": 2, "maybe-win": 2, "cursed-win": 1, "draw": 1, "blessed-loss": 1, "maybe-loss": 0, "loss": 0, "unknown": None}


def tablebase(fen: str) -> dict:
    if fen not in _tb:
        url = "https://tablebase.lichess.ovh/standard?" + urllib.parse.urlencode({"fen": fen})
        for _ in range(5):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                    _tb[fen] = json.load(r)
                break
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    time.sleep(60)
                    continue
                raise
        time.sleep(0.3)
        global _tb_new
        _tb_new += 1
        if _tb_new % 50 == 0:
            save_tb()
    return _tb[fen]


def tb_outcome_after(fen: str, uci: str):
    """수를 둔 사람 시점의 결과 등급 (2=승, 1=무, 0=패)."""
    data = tablebase(fen)
    for m in data["moves"]:
        if m["uci"] == uci:
            # moves의 category는 수를 둔 뒤 상대 시점이다
            r = RANK.get(m["category"])
            return None if r is None else 2 - r
    return None


def tb_best(fen: str):
    data = tablebase(fen)
    r = RANK.get(data["category"])
    return None if r is None else r


# ---------- 엔진 ----------
class SFPlayer:
    def __init__(self, name, skill=None, depth=None, movetime=None):
        self.name, self.skill, self.depth, self.movetime = name, skill, depth, movetime
        self.eng = chess.engine.SimpleEngine.popen_uci(str(SF))
        opts = {"Threads": 2, "Hash": 256}
        if skill is not None:
            opts["Skill Level"] = skill
        self.eng.configure(opts)

    def move(self, board):
        lim = chess.engine.Limit(depth=self.depth, time=self.movetime)
        return self.eng.play(board, lim).move.uci()

    def close(self):
        self.eng.quit()


class MaiaPlayer:
    """Maia-3 (UCI). 포지션마다 수를 둔 사람의 레이팅으로 맞춘다."""
    def __init__(self, name, model="5m", temperature=0.0):
        self.name = name
        self.eng = chess.engine.SimpleEngine.popen_uci(
            [str(ROOT / ".venv/bin/maia3-uci"), "--model", model, "--device", "cpu",
             "--temperature", str(temperature), "--seed", "1"], timeout=600)

    def move(self, board, elo=2000):
        self.eng.configure({"SelfElo": elo, "OppoElo": elo})
        return self.eng.play(board, chess.engine.Limit(nodes=1)).move.uci()

    def close(self):
        self.eng.quit()


def make_players(names):
    table = {
        "sf": lambda: SFPlayer("Stockfish 최강 (깊이 16)", depth=16),
        "sf10": lambda: SFPlayer("Stockfish Skill 10 (0.1초)", skill=10, movetime=0.1),
        "sf3": lambda: SFPlayer("Stockfish Skill 3 (0.1초)", skill=3, movetime=0.1),
        "maia5": lambda: MaiaPlayer("Maia-3 5M (argmax)", "5m", 0.0),
        "maia5t": lambda: MaiaPlayer("Maia-3 5M (T=1 샘플링)", "5m", 1.0),
        "maia23": lambda: MaiaPlayer("Maia-3 23M (argmax)", "23m", 0.0),
        "maia23t": lambda: MaiaPlayer("Maia-3 23M (T=1 샘플링)", "23m", 1.0),
    }
    return [table[n]() for n in names]


def evaluate(engines):
    rows = [json.loads(l) for l in DATA.read_text().splitlines()]
    players = make_players(engines)
    stats = {p.name: {"tb": [0, 0, 0], "big": [0, 0]} for p in players}
    human_tb = [0, 0]  # [실수, 판정 가능 수]
    try:
        for i, r in enumerate(rows):
            board = chess.Board(r["fen"])
            pool = "tb" if r["pieces"] <= 7 else "big"
            if pool == "tb":
                best = tb_best(r["fen"])
                h_out = tb_outcome_after(r["fen"], r["human"])
                if best is not None and h_out is not None:
                    human_tb[1] += 1
                    human_tb[0] += h_out < best
            for p in players:
                mv = p.move(board, r["elo"]) if isinstance(p, MaiaPlayer) else p.move(board)
                s = stats[p.name][pool]
                if pool == "tb":
                    s[0] += mv == r["human"]
                    if best is not None:
                        e_out = tb_outcome_after(r["fen"], mv)
                        if e_out is not None:
                            s[2] += 1
                            s[1] += e_out < best
                else:
                    s[0] += mv == r["human"]
            if (i + 1) % 100 == 0:
                print(f"  {i + 1}/{len(rows)}", file=sys.stderr)
    finally:
        for p in players:
            p.close()
    n_tb = sum(1 for r in rows if r["pieces"] <= 7)
    n_big = len(rows) - n_tb
    print(f"\n포지션: 7기물 이하 {n_tb}개, 8~12기물(퀸 없음) {n_big}개 / 사람 레이팅 {RMIN}~{RMAX}")
    print(f"사람 실수율(7기물 이하, 테이블베이스 결과가 떨어진 수): {human_tb[0]}/{human_tb[1]} = {human_tb[0] / max(1, human_tb[1]):.1%}\n")
    print("| 엔진 | 사람 수 일치 (≤7기물) | 사람 수 일치 (8~12기물) | 실수율 (≤7기물) |")
    print("|---|---|---|---|")
    for p in players:
        s = stats[p.name]
        print(f"| {p.name} | {s['tb'][0] / max(1, n_tb):.1%} | {s['big'][0] / max(1, n_big):.1%} | {s['tb'][1] / max(1, s['tb'][2]):.1%} |")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["collect", "evaluate"])
    ap.add_argument("--tb", type=int, default=400)
    ap.add_argument("--big", type=int, default=400)
    ap.add_argument("--engines", default="sf,sf10,sf3", help="쉼표로 구분: sf,sf10,sf3,maia5,maia5t,maia23,maia23t")
    a = ap.parse_args()
    collect(a.tb, a.big) if a.cmd == "collect" else evaluate(a.engines.split(","))
