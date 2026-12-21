#!/usr/bin/env python3
""""이 수 둬도 되나?" 드릴 데이터: 내 래피드 대국에서 실제로 둔 수를 뽑아 안전/위험으로 판정한다.

근거: docs/improvement_plan.md S7. 평범해 보이는 포지션의 실행 실수(상대 응수를 안 보고 두기)를 잡는 연습.
퍼즐과 달리 "답이 있는지 모르는" 상태를 만들려고, 큰 실수였던 수와 괜찮았던 수를 섞는다.

  1차: 모든 내 수를 얕게(depth 14) 평가 → 승률 손실
  2차: 후보만 깊게(depth 20) 다시 평가, 상대의 응징 수(정답 후보)와 수순을 구한다
  출력: site/data/checks.json (포지션·수·평가만. 계정 이름, 상대, 날짜, 링크는 넣지 않는다)

정의(다른 세션의 400판 분석과 같게):
  승률 = Lichess 식 50 + 50·(2/(1+e^(-0.00368208·cp)) − 1)
  위험 = 승률 15%p 이상 손실 (2차에서 12%p 이상 확인), 안전 = 3%p 이하 (2차에서 5%p 이하 확인)
  내 처음 8수 제외, 남은 시간 30초 미만인 수 제외
  중요 포지션 = 최선수와 차선수의 승률 차 10%p 이상

사용법: .venv/bin/python scripts/check_drill.py [--games 400] [--fetch]
캐시: .cache/check_drill/ (대국별 1차 결과, 후보별 2차 결과)
"""
import argparse
import hashlib
import io
import json
import math
import random
import sys
import time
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
CONTROLS = {"600", "900+10"}
SKIP_MY_MOVES = 8
MIN_CLOCK = 30
D1, D2 = 14, 20
BAD, BAD_CONFIRM = 15, 12
SAFE, SAFE_CONFIRM = 3, 5
CRITICAL_GAP = 10
REFUTE_SLACK = 5   # 상대 수가 최선 응징에서 이만큼 안에 있고
REFUTE_MIN = 10    # 내 승률을 이만큼 이상 깎으면 정답으로 인정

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


def my_moves(g: dict, user: str):
    """한 대국에서 내 수마다 (ply, fen, uci, 남은 시간, 쓴 시간, 직전 상대 수가 잡기·체크였나)."""
    game = chess.pgn.read_game(io.StringIO(g["pgn"]))
    if game is None:
        return None, []
    color = chess.WHITE if g["white"]["username"].lower() == user.lower() else chess.BLACK
    base, _, inc = g["time_control"].partition("+")
    base, inc = float(base), float(inc or 0)
    board = game.board()
    clock = {chess.WHITE: base, chess.BLACK: base}
    out, n_mine, prev = [], 0, None
    for node in game.mainline():
        mv = node.move
        mover = board.turn
        before = clock[mover]
        after = node.clock()
        if mover == color:
            n_mine += 1
            spent = None if after is None else max(0.0, before - after + inc)
            if n_mine > SKIP_MY_MOVES and before >= MIN_CLOCK and board.legal_moves.count() > 1:
                out.append({
                    "ply": board.ply(), "fen": board.fen(), "uci": mv.uci(), "clock": round(before, 1),
                    "spent": None if spent is None else round(spent, 1),
                    "afterCapture": bool(prev and prev[0]), "afterCheck": bool(prev and prev[1]),
                })
        prev = (board.is_capture(mv), board.gives_check(mv))
        board.push(mv)
        if after is not None:
            clock[mover] = after
    return color, out


def pass1(args):
    """대국 하나의 내 수를 얕게 평가한다 (캐시)."""
    g, user = args
    f = CACHE / "p1" / f"{g['uuid']}.json"
    if f.exists():
        return json.loads(f.read_text())
    color, moves = my_moves(g, user)
    res = []
    for m in moves:
        b = chess.Board(m["fen"])
        infos = eng().analyse(b, chess.engine.Limit(depth=D1), multipv=2)
        w_best = wp(infos[0]["score"], color)
        w_second = wp(infos[1]["score"], color) if len(infos) > 1 else w_best
        best = infos[0]["pv"][0].uci()
        if best == m["uci"]:
            w_after = w_best
        else:
            b.push_uci(m["uci"])
            if b.is_game_over():
                w_after = 100.0 if b.is_checkmate() else 50.0
            else:
                w_after = wp(eng().analyse(b, chess.engine.Limit(depth=D1))["score"], color)
        res.append({**m, "color": "w" if color else "b", "before": round(w_best, 1), "gap": round(w_best - w_second, 1),
                    "loss": round(w_best - w_after, 1)})
    f.write_text(json.dumps(res))
    return res


def pass2(m):
    """후보 하나를 깊게 다시 평가하고 응징 수와 수순을 구한다 (캐시)."""
    key = hashlib.sha1((m["fen"] + m["uci"]).encode()).hexdigest()[:12]
    f = CACHE / "p2" / f"{key}.json"
    if f.exists():
        return json.loads(f.read_text())
    color = chess.WHITE if m["color"] == "w" else chess.BLACK
    b = chess.Board(m["fen"])
    infos = eng().analyse(b, chess.engine.Limit(depth=D2), multipv=2)
    w_best = wp(infos[0]["score"], color)
    w_second = wp(infos[1]["score"], color) if len(infos) > 1 else w_best
    best = infos[0]["pv"][0]
    mv = chess.Move.from_uci(m["uci"])
    san = b.san(mv)
    best_san = b.san(best)
    b.push(mv)
    refute, pv, w_after = [], [], None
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
           "refute": refute, "pv": pv, "spent": m["spent"], "afterCapture": m["afterCapture"],
           "afterCheck": m["afterCheck"]}
    f.write_text(json.dumps(res))
    return res


def load_games(n: int) -> list[dict]:
    games = []
    for f in sorted((ROOT / ".cache" / "chesscom").glob("*.json")):
        for g in json.loads(f.read_text()).get("games", []):
            if g.get("rules") == "chess" and g.get("time_control") in CONTROLS and g.get("pgn"):
                games.append(g)
    games.sort(key=lambda g: g["end_time"])
    return games[-n:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=400)
    ap.add_argument("--fetch", action="store_true", help="먼저 Chess.com에서 새 대국을 받는다")
    ap.add_argument("--workers", type=int, default=10)
    a = ap.parse_args()
    user = me.default_user()
    if a.fetch:
        me.fetch(user)
    (CACHE / "p1").mkdir(parents=True, exist_ok=True)
    (CACHE / "p2").mkdir(parents=True, exist_ok=True)
    games = load_games(a.games)
    t0 = time.time()
    with Pool(a.workers) as pool:
        moves = [m for r in pool.imap_unordered(pass1, [(g, user) for g in games]) for m in r]
        print(f"1차: {len(games)}판, 내 수 {len(moves)}개 ({time.time() - t0:.0f}초)", flush=True)
        live = [m for m in moves if 5 <= m["before"] <= 97]  # 이미 끝난 포지션은 뺀다
        bad = [m for m in live if m["loss"] >= BAD]
        safe = [m for m in live if m["loss"] <= SAFE]
        random.Random(0).shuffle(safe)
        safe = safe[: int(len(bad) * 1.5)]
        cands = bad + safe
        items = list(pool.imap_unordered(pass2, cands))
    bad_ok = [x for x in items if x["loss"] >= BAD_CONFIRM and x["refute"]]
    safe_ok = [x for x in items if x["loss"] <= SAFE_CONFIRM]
    for x in bad_ok:
        x["unsafe"] = True
    for x in safe_ok:
        x["unsafe"] = False
    out = sorted(bad_ok + safe_ok, key=lambda x: x["id"])
    quiet = sum(1 for x in bad_ok if not x["critical"])
    OUT.write_text(json.dumps({
        "source": f"내 래피드 최근 {len(games)}판", "generated": time.strftime("%Y-%m-%d"),
        "stats": {"games": len(games), "moves": len(moves), "unsafe": len(bad_ok), "safe": len(safe_ok),
                  "unsafeQuiet": quiet},
        "items": out,
    }, ensure_ascii=False, separators=(",", ":")))
    print(f"2차: 위험 {len(bad_ok)}개(평범한 포지션 {quiet}) · 안전 {len(safe_ok)}개 → {OUT} ({time.time() - t0:.0f}초)")


if __name__ == "__main__":
    main()
