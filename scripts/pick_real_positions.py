#!/usr/bin/env python3
"""실제 사람 대국에서 '사람이 결과를 바꾼' 엔드게임 포지션을 연습 포지션으로 뽑는다.

입력: .cache/endgame_entries.jsonl (scripts/endgame_stats.py)
출력: endgames/real/R<모듈>.pgn  (예: endgames/real/R09_rook.pgn)

고르는 기준
  - 테이블베이스 '승'인데 그 쪽이 못 이긴 포지션 → 목표: 이기기 (그 쪽 색으로)
  - 테이블베이스 '무'인데 진 포지션 → 목표: 비기기 (진 쪽 색으로)
  - 시간패가 아닌 것(기술 실패)을 우선, 너무 쉬운 것(DTZ 4 이하)은 뺀다
  - 같은 재료 유형은 모듈당 최대 2개 (다양성)
"""
import argparse
import collections
import json
import sys
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent))
import human_eval as he  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ENTRIES = ROOT / ".cache" / "endgame_entries.jsonl"
OUTDIR = ROOT / "endgames" / "real"
FILES = {"T1": "R01_basic_mates", "T3": "R03_king_pawn", "T4": "R04_minor_vs_pawn", "T5": "R05_rook_vs_pawn",
         "T6": "R06_rook_core", "T7": "R07_queen_vs_pawn", "T8": "R08_pawn_endings", "T9": "R09_rook_endings",
         "T10": "R10_minor_endings", "T11": "R11_other"}


def main(per_module: int):
    rows = [json.loads(l) for l in ENTRIES.read_text().splitlines()]
    picks = collections.defaultdict(list)
    sig_count = collections.Counter()
    # 기술 실패(시간패 아님) 먼저
    rows.sort(key=lambda r: r["termination"] == "Time forfeit")
    for r in rows:
        mod = r["module"].split()[0]
        if mod not in FILES or len(picks[mod]) >= per_module:
            continue
        if r["tb"] == 1 and r["result"] < 1:
            goal, strong = "win", True          # 재료가 많은 쪽이 이겼어야 함
        elif r["tb"] == 0 and r["result"] != 0:
            goal, strong = "draw", r["result"] == -1  # 진 쪽이 지켰어야 함
        elif r["tb"] == -1 and r["result"] < 0:
            continue
        else:
            continue
        if sig_count[(mod, r["sig"], goal)] >= 2:
            continue
        b = chess.Board(r["fen"])
        tb = he.tablebase(b.fen())
        if abs(tb.get("dtz") or 0) <= 4 and goal == "win":
            continue
        # 재료가 많은 쪽 색 찾기
        wv = sum(len(b.pieces(pt, chess.WHITE)) * v for pt, v in ((5, 9), (4, 5), (3, 3), (2, 3), (1, 1)))
        bv = sum(len(b.pieces(pt, chess.BLACK)) * v for pt, v in ((5, 9), (4, 5), (3, 3), (2, 3), (1, 1)))
        strong_color = chess.WHITE if wv >= bv else chess.BLACK
        color = strong_color if strong else not strong_color
        sig_count[(mod, r["sig"], goal)] += 1
        picks[mod].append({"fen": b.fen(), "goal": goal, "side": "w" if color else "b", "sig": r["sig"],
                           "module": mod, "time": r["termination"] == "Time forfeit", "site": r["site"],
                           "dtz": tb.get("dtz")})
    OUTDIR.mkdir(parents=True, exist_ok=True)
    total = 0
    for mod, ps in picks.items():
        if not ps:
            continue
        out = []
        for i, p in enumerate(ps, 1):
            what = "이기지 못했다" if p["goal"] == "win" else "지켜야 할 무승부를 졌다"
            ev = f"{mod}-R{i}: 실전 {p['sig']} — {'이기기' if p['goal'] == 'win' else '비기기'}"
            tags = [("Event", ev), ("Module", mod), ("Goal", p["goal"])] + ([("Side", "b")] if p["side"] == "b" else []) + [
                ("Topic", f"실전 ({p['sig']})"),
                ("Source", f"Lichess 실제 대국 {p['site']} (레이팅 1800~2200){' · 시간패' if p['time'] else ''}"),
                ("SetUp", "1"), ("FEN", p["fen"]), ("Result", "*")]
            note = (f"실제 대국에서 이 쪽은 {what}. 테이블베이스 기준으로는 {'이기는' if p['goal'] == 'win' else '비기는'} 포지션이다. "
                    "정답표 상대로 끝까지 둬 보고, 틀린 지점을 이론 모듈과 연결해 본다.")
            out.append("\n".join(f'[{a} "{b}"]' for a, b in tags) + f"\n\n{{ {note} }} *\n")
        (OUTDIR / f"{FILES[mod]}.pgn").write_text("\n".join(out), encoding="utf-8")
        total += len(ps)
        print(f"{mod}: {len(ps)}개 → endgames/real/{FILES[mod]}.pgn")
    he.save_tb()
    print(f"총 {total}개")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-module", type=int, default=6)
    main(ap.parse_args().per_module)
