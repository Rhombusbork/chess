#!/usr/bin/env python3
"""endgames/*.pgn의 포지션을 테이블베이스로 검증한다.

각 포지션의 [Goal](win/draw)이 [Side](기본: 수를 둘 차례인 쪽이 아니라 백, 지정 시 그 색) 기준 테이블베이스 판정과 맞는지 본다.
Side 생략 시 '목표를 노리는 쪽'은 백으로 본다.
"""
import sys
from pathlib import Path

import chess
import chess.pgn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import human_eval as he  # noqa: E402
from lessons_lib import practice_games  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STM = {"win": 1, "cursed-win": 0, "draw": 0, "blessed-loss": 0, "loss": -1}


def main() -> int:
    bad = total = 0
    def games():
        for path in sorted((ROOT / "endgames").rglob("*.pgn")):
            with path.open(encoding="utf-8") as f:
                while (g := chess.pgn.read_game(f)) is not None:
                    yield path, g
        for g in practice_games():
            yield Path("lessons"), g

    for path, g in games():
        if True:
            if True:
                total += 1
                b = g.board()
                if not b.is_valid():
                    print(f"✗ {path.name} / {g.headers['Event']}: 불가능한 포지션 (status {b.status()})")
                    bad += 1
                    continue
                side = chess.BLACK if g.headers.get("Side", "w") == "b" else chess.WHITE
                cat = he.tablebase(b.fen()).get("category")
                if cat not in STM:
                    print(f"? {path.name} / {g.headers['Event']}: 판정 불가 ({cat})")
                    bad += 1
                    continue
                v = STM[cat] if b.turn == side else -STM[cat]
                actual = {1: "win", 0: "draw", -1: "loss"}[v]
                ok = actual == g.headers.get("Goal")
                bad += not ok
                mark = "✓" if ok else "✗"
                print(f"{mark} {g.headers['Event']}: 목표 {g.headers.get('Goal')} / 테이블베이스 {actual} ({cat}, dtz {he.tablebase(b.fen()).get('dtz')})")
    he.save_tb()
    print(f"\n{total}개 중 불일치 {bad}개")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
