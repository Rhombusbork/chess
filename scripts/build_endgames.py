#!/usr/bin/env python3
"""endgames/**/*.pgn → site/data/endgames.json

PGN 한 게임 = 엔드게임 포지션 하나. 필요한 태그:
  [FEN], [Module] (T1~T11 등), [Goal] (win | draw), [Side] (w | b, 생략 시 w = 내가 두는 색)
  [Topic], [Source] (선택). 첫 주석 = 한 줄 방법.
오류(빌드 실패): 불가능한 포지션, Goal·Side 값 오류, 같은 포지션 중복.
테이블베이스 검증(목표가 실제로 맞는지)은 네트워크가 필요해서 여기서 하지 않는다 → scripts/verify_endgames.py
"""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import chess
import chess.pgn

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lessons_lib import all_lessons  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "endgames"
OUT = ROOT / "site" / "data" / "endgames.json"

# 모듈별 기본 핵심 아이디어 (endgames/lessons/_ideas.md). PGN의 [Ideas "O, K"] 태그가 있으면 그것을 쓴다.
MODULE_IDEAS = {"T1": "K", "T2": "O, K", "T3": "O, K, P", "T4": "P, F", "T5": "K, B, P", "T6": "B, R, F",
                "T7": "K, F", "T8": "O, K, P", "T9": "R, K, P", "T10": "K, P, F"}

MODULES = {
    "T1": "기본 메이트", "T2": "킹과 대립", "T3": "킹+폰 대 킹", "T4": "마이너 대 폰", "T5": "룩 대 폰",
    "T6": "룩 엔드게임 핵심", "T7": "퀸 대 폰", "T8": "폰 엔드게임 심화", "T9": "룩 엔드게임 심화",
    "T10": "비숍·나이트 엔드게임", "T11": "기타 재료",
}


def main() -> int:
    errors, positions, seen = [], {}, {}
    # 지식 레슨 먼저 읽는다: PGN 포지션의 [Lesson "M1, N1"] 태그(이 포지션을 두기 전에 읽을 이론)를 검사하려고
    lessons, lerr = all_lessons()
    errors += lerr
    lesson_ids = {l["id"] for l in lessons}
    for path in sorted(SRC.rglob("*.pgn")):
        with path.open(encoding="utf-8") as f:
            k = 0
            while (g := chess.pgn.read_game(f)) is not None:
                k += 1
                h = g.headers
                where = f"{path.relative_to(ROOT)} #{k} ({h.get('Event', '?')})"
                if "FEN" not in h:
                    errors.append(f"{where}: FEN 태그 없음")
                    continue
                b = g.board()
                if not b.is_valid():
                    errors.append(f"{where}: 불가능한 포지션 (status {b.status()})")
                    continue
                goal, side = h.get("Goal"), h.get("Side", "w")
                if goal not in ("win", "draw") or side not in ("w", "b"):
                    errors.append(f"{where}: Goal(win|draw) 또는 Side(w|b) 값 오류")
                    continue
                key = f"{b.epd()}|{side}|{goal}"
                if key in seen:
                    errors.append(f"{where}: {seen[key]}와 같은 포지션·목표")
                    continue
                seen[key] = where
                pid = "eg-" + hashlib.sha1(key.encode()).hexdigest()[:10]
                module = h.get("Module", "T11")
                lesson_tags = [x.strip() for x in h.get("Lesson", "").split(",") if x.strip()]
                for x in lesson_tags:
                    if x not in lesson_ids:
                        errors.append(f"{where}: Lesson 태그의 레슨 {x}가 없음")
                positions[pid] = {
                    "name": h.get("Event", ""), "module": module, "fen": b.fen(), "goal": goal, "side": side,
                    "topic": h.get("Topic", ""), "source": h.get("Source", ""),
                    "method": (g.comment or "").strip(), "pieces": chess.popcount(b.occupied),
                    "ideas": [x.strip() for x in h.get("Ideas", MODULE_IDEAS.get(module, "")).split(",") if x.strip()],
                    "lessons": lesson_tags,
                }
    # 지식 레슨의 연습 포지션 (모듈 = 레슨 id)
    for l in lessons:
        MODULES[l["id"]] = l["title"]
        for pid, p in l["practice"].items():
            key = f"{chess.Board(p['fen']).epd()}|{p['side']}|{p['goal']}"
            if key in seen:
                errors.append(f"{l['file']}: {seen[key]}와 같은 포지션·목표")
                continue
            seen[key] = l["file"]
            positions[pid] = {**p, "ideas": l["ideas"], "lessons": [l["id"]]}
    for e in errors:
        print("[오류]", e)
    if errors:
        print(f"빌드 실패: 오류 {len(errors)}개")
        return 1
    order = lambda m: ("TGD".find(m[0]) if m[0] in "TGD" else 9, int(m[1:]) if m[1:].isdigit() else 99, m)  # noqa: E731
    modules = []
    for m in sorted({p["module"] for p in positions.values()}, key=order):
        modules.append({"id": m, "name": MODULES.get(m, m),
                        "positions": [pid for pid, p in positions.items() if p["module"] == m]})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                               "modules": modules, "positions": positions}, ensure_ascii=False, indent=1))
    print(f"빌드 성공: 모듈 {len(modules)}개, 포지션 {len(positions)}개 → {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
