#!/usr/bin/env python3
"""레퍼토리에 빠진 상대 수 찾기 (흑 코스: black_french, black_kid).

우리 라인의 포지션을 처음부터 따라가며(수순 전환은 같은 포지션으로 합침) 상대 차례마다
Lichess 빈도를 조회하고, 어느 라인에도 없는 수를 '첫 수 이후 도달 확률' 순으로 출력한다.
사용법: .venv/bin/python scripts/find_gaps.py black_french [--ratings 1400,1600] [--min 0.003]
조회는 .cache/explorer.json에 캐시. 처음에는 몇 분 걸린다(초당 1회 제한).
"""
import argparse
import sys
from pathlib import Path

import chess
import chess.pgn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import explore as ex  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIRST = {"black_french": "e4", "black_kid": "d4"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("course", choices=FIRST)
    ap.add_argument("--ratings", default="1400,1600")
    ap.add_argument("--min", type=float, default=0.003, help="보고할 최소 도달 확률")
    a = ap.parse_args()
    ex.RATINGS = a.ratings
    tree, where = {}, {}
    for f in sorted((ROOT / "repertoire" / a.course).glob("*.pgn")):
        with open(f) as fh:
            while g := chess.pgn.read_game(fh):
                b = g.board()
                for m in g.mainline_moves():
                    tree.setdefault(b.epd(), {})[m] = None
                    where.setdefault(b.epd(), g.headers["Event"].split(":")[0])
                    b.push(m)
                where.setdefault(b.epd(), g.headers["Event"].split(":")[0] + " 끝")
    b = chess.Board()
    b.push_san(FIRST[a.course])
    level, gaps, asked = {b.epd(): (1.0, b)}, [], 0
    while level:  # 한 수씩 내려가며 같은 포지션의 도달 확률을 더한다
        nxt = {}

        def add(board, r):
            k = board.epd()
            nxt[k] = (nxt.get(k, (0, 0))[0] + r, board)

        for k, (reach, b) in level.items():
            moves = tree.get(k)
            if not moves or reach < a.min:
                continue
            if b.turn == chess.BLACK:  # 내 수(메인 하나)
                c = b.copy(); c.push(next(iter(moves))); add(c, reach)
                continue
            d = ex.query(b); n = ex.total(d); asked += 1
            for i, m in enumerate(d["moves"]):
                mv = b.parse_san(m["san"]); f = ex.total(m) / n
                c = b.copy(); c.push(mv)
                if mv in moves or c.epd() in tree:
                    add(c, reach * f)
                elif reach * f >= a.min:
                    gaps.append((reach * f, i + 1, f, ex.score(m, chess.WHITE), ex.total(m), where[k], ex.seq_str(c)))
        level = nxt
    print(f"조회 포지션 {asked}개, 레이팅 {a.ratings}")
    for r, i, f, s, n, w, q in sorted(gaps, reverse=True):
        print(f"{r:.2%} {i}위 {f:.0%} 백{s:.0%} n={n} [{w}] {q}")
    print("DONE")


if __name__ == "__main__":
    main()
