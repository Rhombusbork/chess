#!/usr/bin/env python3
"""endgames/lessons/*.md → site/data/lessons.json (엔드게임 지식 레슨)

형식은 scripts/lessons_lib.py 참고. 오류(빌드 실패): 머리말 누락, 불법 수, 불가능한 포지션, 7기물 넘는 연습 포지션.
수의 정확성(테이블베이스·Stockfish)은 네트워크·엔진이 필요해서 여기서 하지 않는다 → scripts/verify_lessons.py
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lessons_lib import ROOT, all_lessons, parse_ideas  # noqa: E402

OUT = ROOT / "site" / "data" / "lessons.json"


def main() -> int:
    lessons, errors = all_lessons()
    for e in errors:
        print("[오류]", e)
    if errors:
        print(f"빌드 실패: 오류 {len(errors)}개")
        return 1
    ids = [l["id"] for l in lessons]
    if len(ids) != len(set(ids)):
        print("[오류] 레슨 id 중복")
        return 1
    for l in lessons:
        l.pop("practice")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                               "ideas": parse_ideas(), "lessons": lessons}, ensure_ascii=False, indent=1))
    nb = sum(b["type"] == "board" for l in lessons for b in l["blocks"])
    npr = sum(b["type"] == "practice" for l in lessons for b in l["blocks"])
    print(f"빌드 성공: 레슨 {len(lessons)}개, 예시 보드 {nb}개, 연습 {npr}개 → {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
