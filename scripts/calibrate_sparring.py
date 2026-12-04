#!/usr/bin/env python3
"""스파링 상대의 강도 표: 엔진·레이팅 R·저항 수준 p별 실수율.

사람 엔드게임 포지션(7기물 이하, .cache/human_endgames.jsonl)에서 scripts/sparring.py의 상대 수 고르기를
그대로 돌려, 테이블베이스 결과를 떨어뜨리는 수의 비율을 잰다. 사람의 실수율과 비교한다.

사용법: .venv/bin/python scripts/calibrate_sparring.py [--n 400]
"""
import argparse
import json
import random
import sys
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent))
import human_eval as he  # noqa: E402
import sparring as sp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def main(n: int):
    random.seed(7)
    rows = [json.loads(l) for l in (ROOT / ".cache/human_endgames.jsonl").read_text().splitlines()]
    rows = [r for r in rows if r["pieces"] <= 7][:n]
    human = sum(he.tb_outcome_after(r["fen"], r["human"]) < he.tb_best(r["fen"]) for r in rows
                if he.tb_best(r["fen"]) is not None and he.tb_outcome_after(r["fen"], r["human"]) is not None)
    print(f"포지션 {len(rows)}개 (7기물 이하, 사람 레이팅 1800~2200). 사람 실수율 {human / len(rows):.1%}\n")
    print("| 엔진 | R | p | 실수율 |")
    print("|---|---|---|---|")
    for key in sp.POOL:
        for R in (1500, 1900, 2300):
            for p in (0.7, 0.85, 0.95):
                sess = {"engine": key, "R": R, "p": p}
                err = cnt = 0
                for r in rows:
                    b = chess.Board(r["fen"])
                    best = he.tb_best(r["fen"])
                    if best is None:
                        continue
                    mv, _ = sp.opponent_move(sess, b)
                    out = he.tb_outcome_after(r["fen"], mv.uci())
                    if out is None:
                        continue
                    cnt += 1
                    err += out < best
                print(f"| {sp.POOL[key]['label']} | {R} | {p} | {err / max(1, cnt):.1%} |", flush=True)
    he.save_tb()
    for e in sp._engines.values():
        e.quit()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=400)
    main(ap.parse_args().n)
