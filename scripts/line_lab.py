#!/usr/bin/env python3
"""라인 연구 도구: 포지션마다 Lichess 2000+ 빈도와 Stockfish 후보수를 함께 본다.

사용법:
  .venv/bin/python scripts/line_lab.py "1.Nf3 d5 2.g3 Nf6"          # 마지막 포지션만
  .venv/bin/python scripts/line_lab.py --all "1.Nf3 d5 2.g3 Nf6"    # 모든 포지션
  옵션: --depth 18 --multipv 3

출력: 차례, 엔진 평가(백 시점), 엔진 후보수 multipv, Lichess 상위 수(판 수, 백 득점률)
Lichess 쿼리는 scripts/explore.py와 같은 캐시(.cache/explorer.json)를 쓴다.
"""
import argparse
import os
import re
import sys
from pathlib import Path

import chess
import chess.engine

sys.path.insert(0, str(Path(__file__).resolve().parent))
from explore import query, total  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SF = os.environ.get("STOCKFISH", str(ROOT / ".cache/stockfish/stockfish/stockfish-linux-x86-64-universal"))


def parse_seq(text: str) -> list[str]:
    toks = re.sub(r"\d+\.(\.\.)?", " ", text).split()
    return [t for t in toks if t not in ("*",)]


def show(board: chess.Board, eng, depth: int, multipv: int, label: str):
    infos = eng.analyse(board, chess.engine.Limit(depth=depth), multipv=multipv)
    eng_txt = ", ".join(
        f"{board.san(i['pv'][0])} {i['score'].white().score(mate_score=10000) / 100:+.2f}" for i in infos if i.get("pv"))
    data = query(board)
    n_all = sum(total(m) for m in data["moves"])
    li = []
    for m in data["moves"][:6]:
        n = total(m)
        if not n:
            continue
        sc = (m["white"] + 0.5 * m["draws"]) / n
        li.append(f"{m['san']} {n}판({n / n_all:.0%}) 백{sc:.0%}")
    side = "백" if board.turn else "흑"
    print(f"{label}  [{side} 차례]")
    print(f"   엔진: {eng_txt}")
    print(f"   Lichess(총 {n_all}판): {', '.join(li) or '데이터 없음'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("seq")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--depth", type=int, default=18)
    ap.add_argument("--multipv", type=int, default=3)
    ap.add_argument("--walk", type=int, default=0, help="끝에서 양쪽 최다 빈도 수로 N수(ply) 더 진행")
    ap.add_argument("--min-games", type=int, default=30, help="walk 중 이보다 판 수가 적으면 멈춤")
    ap.add_argument("--me", choices=["w", "b"], default="w", help="walk에서 내 색: 내 차례엔 엔진 손실 tol 이내 수 중 최다 빈도")
    ap.add_argument("--tol", type=float, default=0.3)
    args = ap.parse_args()

    eng = chess.engine.SimpleEngine.popen_uci(SF)
    eng.configure({"Threads": max(1, (os.cpu_count() or 2) - 2), "Hash": 512})
    board = chess.Board()
    sans = parse_seq(args.seq)
    for i, s in enumerate(sans):
        if args.all:
            show(board, eng, args.depth, args.multipv, " ".join(sans[:i]) or "(시작)")
        board.push_san(s)
    show(board, eng, args.depth, args.multipv, " ".join(sans))
    for _ in range(args.walk):
        moves = [m for m in query(board)["moves"] if total(m) >= args.min_games]
        if not moves:
            print("   (데이터 부족으로 멈춤)")
            break
        pick = moves[0]["san"]
        if board.turn == (args.me == "w"):
            infos = eng.analyse(board, chess.engine.Limit(depth=args.depth), multipv=5)
            sign = 1 if board.turn else -1
            evals = {board.san(i["pv"][0]): sign * i["score"].white().score(mate_score=10000) / 100 for i in infos}
            best = max(evals.values())
            ok = [m["san"] for m in moves if m["san"] in evals and best - evals[m["san"]] <= args.tol]
            pick = ok[0] if ok else max(evals, key=evals.get)
            if pick != moves[0]["san"]:
                print(f"   → 내 수: 최다 빈도 {moves[0]['san']} 대신 {pick} (엔진)")
        board.push_san(pick)
        sans.append(pick)
        show(board, eng, args.depth, args.multipv, "… " + " ".join(sans[-6:]))
    if args.walk:
        print("\n최종 수순:", chess.Board().variation_san(board.move_stack))
    eng.quit()


if __name__ == "__main__":
    main()
