#!/usr/bin/env python3
"""지식 레슨(endgames/lessons/*.md)의 예시 수순을 테이블베이스·Stockfish로 검증한다.

- 7기물 이하: 모든 수가 둔 쪽의 테이블베이스 결과를 지켜야 한다. '?'·'??'·'?!'를 붙인 수는 결과를 바꿔야 한다.
- 8기물 이상: Stockfish(깊이 --depth). 표시 없는 수가 최선보다 --tol 폰 넘게 잃으면 경고,
  '?' 수는 1폰 넘게 잃거나 판정(승 ±2.5 / 무)을 바꿔야 한다.
- 보드의 [Result "1-0" | "0-1" | "1/2-1/2"]는 시작 포지션의 판정 주장이다. 확인한다.
연습 포지션(practice)은 scripts/verify_endgames.py가 검증한다.

사용법: .venv/bin/python scripts/verify_lessons.py [--depth 22] [--tol 0.6] [파일...]
"""
import argparse
import sys
from pathlib import Path

import chess
import chess.engine

sys.path.insert(0, str(Path(__file__).resolve().parent))
import human_eval as he  # noqa: E402
from lessons_lib import LESSONS, ROOT, BLOCK, read_game, lesson_paths  # noqa: E402

eng = None


def sf(board, depth):
    global eng
    if eng is None:
        eng = chess.engine.SimpleEngine.popen_uci(str(he.SF))
        eng.configure({"Threads": 4, "Hash": 512})
    info = eng.analyse(board, chess.engine.Limit(depth=depth))
    return info["score"].pov(board.turn).score(mate_score=10000) / 100, info.get("pv", [None])[0]


def cls(v):
    return 2 if v >= 2.5 else 0 if v <= -2.5 else 1


def check_board(text, depth, tol):
    g = read_game(text)
    b = g.board()
    problems, notes = [], []
    claim = g.headers.get("Result", "*")
    if claim in ("1-0", "0-1", "1/2-1/2"):
        want = {"1-0": 2, "1/2-1/2": 1, "0-1": 0}[claim]
        if chess.popcount(b.occupied) <= 7:
            r = he.tb_best(b.fen())
            got = r if b.turn else (None if r is None else 2 - r)
            src = "TB"
        else:
            v, _ = sf(b, depth)
            got = cls(v if b.turn else -v)
            src = f"SF {v if b.turn else -v:+.2f}"
        if got != want:
            problems.append(f"시작 판정 주장 {claim} ≠ {src} {got}")
        else:
            notes.append(f"시작 {claim} ✓ ({src})")
    for node in g.mainline():
        mv, before = node.move, node.parent.board()
        bad = bool(node.nags & {2, 4, 6})
        tag = f"{before.fullmove_number}{'.' if before.turn else '...'}{before.san(mv)}"
        if chess.popcount(before.occupied) <= 7:
            best, out = he.tb_best(before.fen()), he.tb_outcome_after(before.fen(), mv.uci())
            if best is None or out is None:
                notes.append(f"{tag}: TB 판정 불가")
                continue
            if bad and out >= best:
                problems.append(f"{tag}?: 결과를 바꾸지 않음 (TB {best}→{out})")
            if not bad and out < best:
                alt = [m["san"] for m in he.tablebase(before.fen())["moves"] if 2 - he.RANK.get(m["category"], 1) == best][:4]
                problems.append(f"{tag}: 결과를 바꿈 (TB {best}→{out}). 결과 지키는 수: {', '.join(alt)}")
        else:
            vb, bm = sf(before, depth)
            after = node.board()
            if after.is_game_over():
                continue
            va, _ = sf(after, depth)
            va = -va
            loss = vb - va
            if bad and not (loss > 1.0 or cls(va) < cls(vb)):
                problems.append(f"{tag}?: 손실 {loss:.2f}뿐 ({vb:+.2f}→{va:+.2f})")
            if not bad and (cls(va) < cls(vb) or loss > tol):
                problems.append(f"{tag}: 손실 {loss:.2f} ({vb:+.2f}→{va:+.2f}), 최선 {before.san(bm) if bm else '?'}")
    return problems, notes


def main(depth, tol, files):
    paths = [Path(f) for f in files] if files else lesson_paths()
    bad = total = 0
    for path in paths:
        text = path.read_text(encoding="utf-8")
        for k, bm in enumerate([m for m in BLOCK.finditer(text) if m.group(1) == "board"], 1):
            total += 1
            line = text[:bm.start()].count("\n") + 1
            try:
                problems, notes = check_board(bm.group(2), depth, tol)
            except ValueError as e:
                problems, notes = [str(e)], []
            mark = "✗" if problems else "✓"
            bad += bool(problems)
            print(f"{mark} {path.name}:{line} 보드 {k} {' · '.join(notes)}")
            for p in problems:
                print("    -", p)
    he.save_tb()
    if eng:
        eng.quit()
    print(f"\n보드 {total}개 중 문제 {bad}개")
    return 1 if bad else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--depth", type=int, default=22)
    ap.add_argument("--tol", type=float, default=0.6)
    ap.add_argument("files", nargs="*")
    a = ap.parse_args()
    sys.exit(main(a.depth, a.tol, a.files))
