#!/usr/bin/env python3
""""이 수 둬도 될까?" 드릴 데이터: 실제 대국에서 둔 수를 뽑아 안전/위험으로 판정한다.

근거: docs/improvement_plan.md S7. 평범해 보이는 포지션의 실행 실수(상대 응수를 안 보고 두기)를 잡는 연습.
퍼즐과 달리 "답이 있는지 모르는" 상태를 만들려고, 큰 실수였던 수와 괜찮았던 수를 섞는다.

출처 두 가지
  mine    : 내 Chess.com 래피드(10분, 15+10) 최근 N판의 내 수
  lichess : Lichess 공개 DB의 래피드·클래식, 두 대국자 모두 1600~2100 (내 수준 부근).
            대국에 이미 붙은 [%eval]로 후보를 고르고, 대국당 최대 2개, 오프닝·미들게임·엔드게임을 고루 뽑는다.

단계
  1차: 후보 고르기 (mine: 모든 내 수를 depth 14로 평가 / lichess: DB 평가값 사용)
  2차: 후보만 depth 20으로 다시 평가, 상대의 응징 수(정답 후보)와 수순을 구한다
  출력: site/data/checks.json (포지션·수·평가만. 계정 이름, 상대, 날짜, 링크는 넣지 않는다)

정의(다른 세션의 400판 분석과 같게)
  승률 = Lichess 식 50 + 50·(2/(1+e^(-0.00368208·cp)) − 1)
  위험 = 승률 15%p 이상 손실 (2차에서 12%p 이상 확인), 안전 = 3%p 이하 (2차에서 5%p 이하 확인)
  처음 8수 제외, 남은 시간 30초 미만인 수 제외, 승률 5% 미만·97% 초과(이미 끝난) 포지션 제외
  중요 포지션 = 최선수와 차선수의 승률 차 10%p 이상

사용법
  .venv/bin/python scripts/check_drill.py mine [--games 400] [--fetch]
  .venv/bin/python scripts/check_drill.py lichess [--n 600]
  (각 명령은 결과를 .cache/check_drill/items_<출처>.json에 두고, 있는 출처를 모두 합쳐 checks.json을 다시 쓴다)
"""
import argparse
import hashlib
import io
import json
import math
import random
import sys
import time
import urllib.request
from multiprocessing import Pool
from pathlib import Path

import chess
import chess.engine
import chess.pgn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import my_endgames as me  # noqa: E402  (Chess.com 받기, 계정 이름)

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "check_drill"
OUT = ROOT / "site" / "data" / "checks.json"
SF = ROOT / ".cache/stockfish/stockfish/stockfish-linux-x86-64-universal"
DB_URL = "https://database.lichess.org/standard/lichess_db_standard_rated_2026-10.pgn.zst"
UA = {"User-Agent": "chess-study-tool/0.1"}
CONTROLS = {"600", "900+10"}
LI_ELO = (1600, 2100)
SKIP_MOVES = 8
MIN_CLOCK = 30
D1, D2 = 14, 20
BAD, BAD_CONFIRM = 15, 12
SAFE, SAFE_CONFIRM = 3, 5
CRITICAL_GAP = 10
REFUTE_SLACK = 5   # 상대 수가 최선 응징에서 이만큼 안에 있고
REFUTE_MIN = 10    # 내 승률을 이만큼 이상 깎으면 정답으로 인정
VAL = {chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}

_engine = None


def eng():
    global _engine
    if _engine is None:
        _engine = chess.engine.SimpleEngine.popen_uci(str(SF))
        _engine.configure({"Threads": 1, "Hash": 64})
    return _engine


def wp(score: chess.engine.PovScore, color: chess.Color) -> float:
    s = score.pov(color)
    if s.is_mate():
        return 100.0 if s.mate() > 0 else 0.0
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * s.score())) - 1)


def phase(b: chess.Board) -> str:
    """오프닝(12수 이내) / 엔드게임(양쪽 기물 점수 합 16 이하, 폰·킹 제외) / 미들게임"""
    if b.fullmove_number <= 12:
        return "opening"
    mat = sum(VAL.get(p.piece_type, 0) for p in b.piece_map().values())
    return "endgame" if mat <= 16 else "middlegame"


def game_moves(game: chess.pgn.Game, colors: set, tc: str, with_eval: bool = False) -> list[dict]:
    """대국에서 colors 쪽 수마다 포지션, 남은 시간, 쓴 시간, 직전 상대 수 정보 (with_eval이면 DB 평가로 승률 손실도)."""
    base, _, inc = tc.partition("+")
    base, inc = float(base), float(inc or 0)
    board = game.board()
    clock = {chess.WHITE: base, chess.BLACK: base}
    out, n = [], {chess.WHITE: 0, chess.BLACK: 0}
    prev, prev_eval = None, chess.engine.PovScore(chess.engine.Cp(20), chess.WHITE)
    for node in game.mainline():
        mv, mover = node.move, board.turn
        before, after = clock[mover], node.clock()
        ev = node.eval() if with_eval else None
        if mover in colors:
            n[mover] += 1
            if n[mover] > SKIP_MOVES and before >= MIN_CLOCK and board.legal_moves.count() > 1:
                m = {"fen": board.fen(), "uci": mv.uci(), "color": "w" if mover else "b", "clock": round(before, 1),
                     "spent": None if after is None else round(max(0.0, before - after + inc), 1),
                     "afterCapture": bool(prev and prev[0]), "afterCheck": bool(prev and prev[1])}
                if with_eval:
                    if ev is None or prev_eval is None:
                        m = None
                    else:
                        m["before"] = round(wp(prev_eval, mover), 1)
                        m["loss"] = round(m["before"] - wp(ev, mover), 1)
                if m:
                    out.append(m)
        prev = (board.is_capture(mv), board.gives_check(mv))
        prev_eval = ev
        board.push(mv)
        if after is not None:
            clock[mover] = after
    return out


# ---------- 내 대국: 1차 ----------
def pass1(args):
    """대국 하나의 내 수를 얕게 평가한다 (캐시)."""
    g, user = args
    f = CACHE / "p1" / f"{g['uuid']}.json"
    if f.exists():
        return json.loads(f.read_text())
    game = chess.pgn.read_game(io.StringIO(g["pgn"]))
    color = chess.WHITE if g["white"]["username"].lower() == user.lower() else chess.BLACK
    res = []
    for m in game_moves(game, {color}, g["time_control"]) if game else []:
        b = chess.Board(m["fen"])
        infos = eng().analyse(b, chess.engine.Limit(depth=D1), multipv=2)
        w_best = wp(infos[0]["score"], color)
        w_second = wp(infos[1]["score"], color) if len(infos) > 1 else w_best
        if infos[0]["pv"][0].uci() == m["uci"]:
            w_after = w_best
        else:
            b.push_uci(m["uci"])
            if b.is_game_over():
                w_after = 100.0 if b.is_checkmate() else 50.0
            else:
                w_after = wp(eng().analyse(b, chess.engine.Limit(depth=D1))["score"], color)
        res.append({**m, "before": round(w_best, 1), "gap": round(w_best - w_second, 1), "loss": round(w_best - w_after, 1)})
    f.write_text(json.dumps(res))
    return res


# ---------- 공통: 2차 ----------
def pass2(m):
    """후보 하나를 깊게 다시 평가하고 응징 수와 수순을 구한다 (캐시)."""
    key = hashlib.sha1((m["fen"] + m["uci"]).encode()).hexdigest()[:12]
    f = CACHE / "p2" / f"{key}.json"
    if f.exists():
        res = json.loads(f.read_text())
    else:
        color = chess.WHITE if m["color"] == "w" else chess.BLACK
        b = chess.Board(m["fen"])
        infos = eng().analyse(b, chess.engine.Limit(depth=D2), multipv=2)
        w_best = wp(infos[0]["score"], color)
        w_second = wp(infos[1]["score"], color) if len(infos) > 1 else w_best
        best = infos[0]["pv"][0]
        mv = chess.Move.from_uci(m["uci"])
        san, best_san = b.san(mv), b.san(best)
        b.push(mv)
        refute, pv = [], []
        if b.is_game_over():
            w_after = 100.0 if b.is_checkmate() else 50.0
        else:
            replies = eng().analyse(b, chess.engine.Limit(depth=D2), multipv=4)
            w_after = wp(replies[0]["score"], color)
            for r in replies:
                w = wp(r["score"], color)
                if w <= w_after + REFUTE_SLACK and w_best - w >= REFUTE_MIN:
                    refute.append(r["pv"][0].uci())
            g = b.copy()
            for x in replies[0]["pv"][:6]:
                pv.append(g.san(x))
                g.push(x)
        res = {"id": key, "fen": m["fen"], "uci": m["uci"], "san": san, "color": m["color"],
               "before": round(w_best, 1), "after": round(w_after, 1), "loss": round(w_best - w_after, 1),
               "critical": w_best - w_second >= CRITICAL_GAP, "bestUci": best.uci(), "bestSan": best_san,
               "refute": refute, "pv": pv}
        f.write_text(json.dumps(res))
    # 대국마다 다른 정보는 캐시 밖에서 붙인다
    res.update({k: m.get(k) for k in ("spent", "afterCapture", "afterCheck", "src", "elo")})
    res["phase"] = phase(chess.Board(m["fen"]))
    return res


def confirm(items: list[dict]) -> list[dict]:
    out = []
    for x in items:
        if x["loss"] >= BAD_CONFIRM and x["refute"]:
            out.append({**x, "unsafe": True})
        elif x["loss"] <= SAFE_CONFIRM:
            out.append({**x, "unsafe": False})
    return out


# ---------- 출처별 ----------
def run_mine(a, pool):
    user = me.default_user()
    if a.fetch:
        me.fetch(user)
    games = []
    for f in sorted((ROOT / ".cache" / "chesscom").glob("*.json")):
        for g in json.loads(f.read_text()).get("games", []):
            if g.get("rules") == "chess" and g.get("time_control") in CONTROLS and g.get("pgn"):
                games.append(g)
    games.sort(key=lambda g: g["end_time"])
    games = games[-a.games:]
    t0 = time.time()
    moves = [m for r in pool.imap_unordered(pass1, [(g, user) for g in games]) for m in r]
    print(f"1차: {len(games)}판, 내 수 {len(moves)}개 ({time.time() - t0:.0f}초)", flush=True)
    live = [m for m in moves if 5 <= m["before"] <= 97]
    bad = [m for m in live if m["loss"] >= BAD]
    safe = [m for m in live if m["loss"] <= SAFE]
    random.Random(0).shuffle(safe)
    cands = [{**m, "src": "mine"} for m in bad + safe[: int(len(bad) * 1.5)]]
    items = confirm(pool.map(pass2, cands))
    return items, f"내 래피드 최근 {len(games)}판"


def lichess_cands(n: int) -> list[dict]:
    """Lichess DB를 흘려 읽으며 [%eval]이 있는 대국에서 후보를 고른다 (캐시)."""
    f = CACHE / "lichess_cands.json"
    if f.exists():
        c = json.loads(f.read_text())
        if len(c) >= n:
            return c
    import zstandard
    want_bad = int(n * 0.4 * 1.3)  # 2차에서 일부 탈락하므로 넉넉히
    want_safe = int(n * 0.6 * 1.3)
    per_phase = {"bad": {}, "safe": {}}
    cap = {"opening": 0.2, "middlegame": 0.5, "endgame": 0.3}  # 단계별 비율 상한
    bad, safe = [], []
    rng = random.Random(1)
    resp = urllib.request.urlopen(urllib.request.Request(DB_URL, headers=UA), timeout=60)
    text = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(resp), encoding="utf-8", errors="replace")
    games = used = 0
    while len(bad) < want_bad or len(safe) < want_safe:
        game = chess.pgn.read_game(text)
        if game is None:
            break
        games += 1
        h = game.headers
        ev = h.get("Event", "")
        if not ("Rapid" in ev or "Classical" in ev):
            continue
        try:
            we, be = int(h.get("WhiteElo", 0)), int(h.get("BlackElo", 0))
        except ValueError:
            continue
        if not (LI_ELO[0] <= we <= LI_ELO[1] and LI_ELO[0] <= be <= LI_ELO[1]):
            continue
        if "[%eval" not in str(game.variations[0].comment if game.variations else ""):
            continue
        ms = [m for m in game_moves(game, {chess.WHITE, chess.BLACK}, h.get("TimeControl", "600+0"), True)
              if 5 <= m["before"] <= 97]
        took = False
        for kind, pool_, want, test in (("bad", bad, want_bad, lambda m: m["loss"] >= BAD),
                                        ("safe", safe, want_safe, lambda m: m["loss"] <= SAFE)):
            cs = [m for m in ms if test(m)]
            rng.shuffle(cs)
            for m in cs:
                ph = phase(chess.Board(m["fen"]))
                if len(pool_) >= want or per_phase[kind].get(ph, 0) >= cap[ph] * want:
                    continue
                per_phase[kind][ph] = per_phase[kind].get(ph, 0) + 1
                pool_.append({**m, "src": "lichess", "elo": we if m["color"] == "w" else be})
                took = True
                break
        used += took
        if games % 20000 == 0:
            print(f"  대국 {games:,} / 사용 {used} / 위험 {len(bad)} / 안전 {len(safe)} {per_phase}", flush=True)
    resp.close()
    c = bad + safe
    f.write_text(json.dumps(c))
    print(f"후보: 대국 {games:,}판 읽음, {used}판에서 위험 {len(bad)} · 안전 {len(safe)}", flush=True)
    return c


def run_lichess(a, pool):
    cands = lichess_cands(a.n)
    items = confirm(pool.map(pass2, cands))
    bad = [x for x in items if x["unsafe"]]
    safe = [x for x in items if not x["unsafe"]]
    random.Random(2).shuffle(safe)
    items = bad + safe[: int(len(bad) * 1.5)]
    return items, f"Lichess 래피드·클래식 {LI_ELO[0]}~{LI_ELO[1]}"


def write_out():
    items, sources = [], []
    for src in ("mine", "lichess"):
        f = CACHE / f"items_{src}.json"
        if f.exists():
            d = json.loads(f.read_text())
            items += d["items"]
            sources.append({"id": src, "label": d["label"], "unsafe": sum(x["unsafe"] for x in d["items"]),
                            "safe": sum(not x["unsafe"] for x in d["items"]),
                            "unsafeQuiet": sum(x["unsafe"] and not x["critical"] for x in d["items"])})
    items.sort(key=lambda x: x["id"])
    OUT.write_text(json.dumps({"generated": time.strftime("%Y-%m-%d"), "sources": sources, "items": items},
                              ensure_ascii=False, separators=(",", ":")))
    for s in sources:
        print(f"{s['label']}: 위험 {s['unsafe']}개(평범한 포지션 {s['unsafeQuiet']}) · 안전 {s['safe']}개")
    print(f"→ {OUT}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", choices=["mine", "lichess", "write"])
    ap.add_argument("--games", type=int, default=400, help="mine: 최근 몇 판")
    ap.add_argument("--fetch", action="store_true", help="mine: 먼저 Chess.com에서 새 대국을 받는다")
    ap.add_argument("--n", type=int, default=600, help="lichess: 문제 수 목표")
    ap.add_argument("--workers", type=int, default=10)
    a = ap.parse_args()
    (CACHE / "p1").mkdir(parents=True, exist_ok=True)
    (CACHE / "p2").mkdir(parents=True, exist_ok=True)
    if a.source != "write":
        with Pool(a.workers) as pool:
            items, label = (run_mine if a.source == "mine" else run_lichess)(a, pool)
        (CACHE / f"items_{a.source}.json").write_text(json.dumps({"label": label, "items": items}))
    write_out()


if __name__ == "__main__":
    main()
