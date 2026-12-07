#!/usr/bin/env python3
"""repertoire/**/*.pgn → site/data/lines.json

검증 (trainer_plan.md 3장):
  오류(빌드 실패): 불법 수 / PGN 파싱 오류 / 하위 변화(괄호) 사용 /
                   레퍼토리 모순(같은 코스, 같은 포지션, 내 차례인데 라인마다 다른 수)
  경고: 같은 수순의 중복 라인 / 주석 없는 내 수 / Structure 태그 누락

수순 바꾸기: flex_lib.py 규칙대로 내 수끼리 순서를 바꿔도 정답으로 받는다(엔진 판정은 build_flex.py →
  repertoire/flex_verdicts.json). 주석에 [%fix]를 쓴 수는 고정, 게임 헤더 [Flex "off"]면 라인 전체 고정.

대안 정답: 내 수의 주석에 [%alt Nh6 f5]처럼 쓰면 그 수들도 정답으로 받는다.
  트레이너는 대안 수를 받아 준 뒤 메인 수로 라인을 이어간다. 대안 수는 합법수여야 하고
  메인 수와 같으면 안 된다(오류). 상대 수에 쓰면 오류.

사용법:
  python3 scripts/build_data.py                       # 기본 경로
  python3 scripts/build_data.py --src DIR --out FILE  # 테스트용
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import logging

import chess
import chess.pgn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flex_lib  # noqa: E402

logging.getLogger("chess.pgn").setLevel(logging.CRITICAL)  # 오류는 game.errors로 직접 보고

ROOT = Path(__file__).resolve().parent.parent

# 폴더 이름 → (코스 이름, 내 색, 표시 순서)
COURSES = {
    "white_kia": ("KIA", "w", 0),
    "black_french": ("프렌치", "b", 1),
    "black_kid": ("KID", "b", 2),
}
STRUCTURES = {"A", "B", "C", "기타"}


class Report:
    def __init__(self):
        self.errors, self.warnings = [], []

    def error(self, where, msg):
        self.errors.append(f"[오류] {where}: {msg}")

    def warn(self, where, msg):
        self.warnings.append(f"[경고] {where}: {msg}")


def pos_key(board: chess.Board) -> str:
    """수 카운터를 뺀 FEN (기물 배치, 차례, 캐슬링, 앙파상)."""
    return board.epd()


def line_id(course: str, ucis: list[str]) -> str:
    h = hashlib.sha1((course + ":" + " ".join(ucis)).encode()).hexdigest()
    return f"{course.split('_')[-1]}-{h[:10]}"


ALT_RE = re.compile(r"\[%alt\s+([^\]]*)\]")
FIX_RE = re.compile(r"\[%fix\]")


def clean_comment(text: str) -> str:
    return re.sub(r"\s+", " ", FIX_RE.sub("", ALT_RE.sub("", text or ""))).strip()


def alt_sans(text: str) -> list[str]:
    return [t for m in ALT_RE.finditer(text or "") for t in m.group(1).split()]


def chapter_name_from_file(stem: str) -> str:
    return re.sub(r"^\d+[_-]?", "", stem).replace("_", " ").strip() or stem


def parse_file(path: Path, course: str, color: str, rep: Report):
    """PGN 파일 하나를 라인 목록으로 바꾼다."""
    rel = path.relative_to(path.parents[1]).as_posix()
    lines, chapter_name = [], None
    with path.open(encoding="utf-8-sig") as f:
        n = 0
        while True:
            game = chess.pgn.read_game(f)
            if game is None:
                break
            n += 1
            where = f"{rel} 게임 {n}"
            name = game.headers.get("Event", "").strip()
            if name and name != "?":
                where += f" ({name})"
            else:
                name = f"{chapter_name_from_file(path.stem)} {n}"

            if game.errors:
                for e in game.errors:
                    rep.error(where, f"PGN 파싱 오류: {e}")
                continue

            if chapter_name is None and game.headers.get("Chapter"):
                chapter_name = game.headers["Chapter"].strip()

            structure = game.headers.get("Structure", "").strip()
            if not structure:
                rep.warn(where, "Structure 태그가 없음 (A/B/C/기타)")
                structure = "기타"
            elif structure not in STRUCTURES:
                rep.warn(where, f"알 수 없는 Structure 값 '{structure}'")

            memorize = game.headers.get("Memorize", "").lower() == "true" or "⚠️" in name
            frequency = game.headers.get("Frequency", "").strip()  # 분기 수의 빈도 (예: "8.Bg5 5%")

            board = game.board()
            if board.fen() != chess.STARTING_FEN:
                rep.error(where, "시작 포지션이 표준 초기 배치가 아님 (FEN 태그 미지원)")
                continue

            moves, node, bad = [], game, False
            if clean_comment(game.comment):
                rep.warn(where, "첫 수 앞의 주석은 표시되지 않음")
            while node.variations:
                if len(node.variations) > 1:
                    rep.error(where, f"{board.fullmove_number}수: 하위 변화(괄호)는 쓰지 않는다. 별도 게임으로 나눌 것")
                    bad = True
                    break
                child = node.variations[0]
                move = child.move
                if move not in board.legal_moves:  # read_game이 대부분 걸러내지만 한 번 더
                    rep.error(where, f"불법 수 {move.uci()}")
                    bad = True
                    break
                mine = (board.turn == chess.WHITE) == (color == "w")
                before = pos_key(board)
                san = board.san(move)
                num = f"{board.fullmove_number}{'.' if board.turn == chess.WHITE else '...'}"
                alts = []
                for a in alt_sans(child.comment):
                    try:
                        am = board.parse_san(a)
                    except ValueError:
                        rep.error(where, f"{num}{san}: 대안 수 {a}가 합법수가 아님")
                        bad = True
                        continue
                    if not mine:
                        rep.error(where, f"{num}{san}: 상대 수에는 대안 정답을 쓸 수 없음")
                        bad = True
                    elif am == move:
                        rep.error(where, f"{num}{san}: 대안 수 {a}가 메인 수와 같음")
                        bad = True
                    else:
                        alts.append({"san": board.san(am), "uci": am.uci()})
                if bad:
                    break
                board.push(move)
                comment = clean_comment(child.comment)
                moves.append({
                    "san": san,
                    "uci": move.uci(),
                    "num": num,
                    "fen_after": board.fen(),
                    "comment": comment,
                    "mine": mine,
                    "_before": before,
                })
                if FIX_RE.search(child.comment or ""):
                    moves[-1]["fix"] = True
                if alts:
                    moves[-1]["alts"] = alts
                node = child
            if bad:
                continue
            if not moves:
                rep.warn(where, "수가 없는 게임은 건너뜀")
                continue
            if not moves[-1]["mine"]:
                rep.warn(where, "라인이 상대 수로 끝남 (내 수로 끝내는 것을 권장)")

            lines.append({
                "name": name,
                "structure": structure,
                "memorize": memorize,
                "frequency": frequency,
                "flex_off": game.headers.get("Flex", "").strip().lower() == "off",
                "moves": moves,
                "_where": where,
            })
    return lines, (chapter_name or chapter_name_from_file(path.stem))


def load_verdicts(src: Path) -> dict:
    f = src / "flex_verdicts.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def add_flex(ln: dict, verdicts: dict, rep: Report, missing: list):
    """순서 바꾸기 허용 맵을 붙인다. 엔진 판정이 없는 포지션은 허용하지 않는다."""
    flex_off = ln.pop("flex_off", False)
    if flex_off:
        return

    def verdict(epd, ply):
        v = verdicts.get(epd)
        if v is None:
            missing.append(epd)
            return False
        return v["ok"]

    flex, _ = flex_lib.enumerate_flex(ln["moves"], verdict)
    if flex:
        ln["flex"] = flex


def build(src: Path, rep: Report):
    courses, all_lines = [], {}
    verdicts, missing = load_verdicts(src), []
    for folder, (cname, color, order) in sorted(COURSES.items(), key=lambda x: x[1][2]):
        cdir = src / folder
        if not cdir.is_dir():
            continue
        course = {"id": folder, "name": cname, "color": color, "chapters": []}
        my_move_at = {}  # pos_key → (uci, san, where)
        seen_seq = {}
        course_lines = []
        for path in sorted(cdir.glob("*.pgn")):
            parsed, chap_name = parse_file(path, folder, color, rep)
            chap_id = f"{folder}/{path.stem}"
            chapter = {"id": chap_id, "name": chap_name, "lines": []}
            for ln in parsed:
                ucis = [m["uci"] for m in ln["moves"]]
                lid = line_id(folder, ucis)
                if lid in seen_seq:
                    rep.warn(ln["_where"], f"수순이 {seen_seq[lid]}와 똑같음 (중복 라인, 건너뜀)")
                    continue
                seen_seq[lid] = ln["_where"]
                # 레퍼토리 모순 검사
                for m in ln["moves"]:
                    if not m["mine"]:
                        continue
                    prev = my_move_at.get(m["_before"])
                    if prev is None:
                        my_move_at[m["_before"]] = (m["uci"], m["num"] + m["san"], ln["_where"])
                    elif prev[0] != m["uci"]:
                        rep.error(
                            ln["_where"],
                            f"레퍼토리 모순: 같은 포지션에서 {m['num']}{m['san']}를 두지만 "
                            f"{prev[2]}에서는 {prev[1]}를 둔다 (포지션: {m['_before']})",
                        )
                add_flex(ln, verdicts, rep, missing)
                ln.update({"course": folder, "chapter": chap_id, "color": color})
                all_lines[lid] = ln
                course_lines.append(ln)
                chapter["lines"].append(lid)
            if chapter["lines"]:
                course["chapters"].append(chapter)
        # 주석 공유: 같은 포지션의 같은 수는 다른 라인에 쓴 주석을 물려받는다 (공통 수순은 한 번만 쓰면 됨)
        known = {}
        for ln in course_lines:
            for m in ln["moves"]:
                if m["comment"]:
                    known.setdefault((m["_before"], m["uci"]), m["comment"])
        for ln in course_lines:
            for m in ln["moves"]:
                m.pop("fix", None)
                if not m["comment"]:
                    m["comment"] = known.get((m["_before"], m["uci"]), "")
                    if m["mine"] and not m["comment"]:
                        rep.warn(ln["_where"], f"{m['num']}{m['san']}: 내 수에 주석이 없음")
                del m["_before"]
            del ln["_where"]
        if course["chapters"]:
            courses.append(course)
    if missing:
        rep.warn("수순 바꾸기", f"엔진 판정이 없는 포지션 {len(set(missing))}개는 순서 바꾸기를 막았음 "
                 "(로컬에서 .venv/bin/python scripts/build_flex.py 실행 후 커밋)")
    return {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "courses": courses,
        "lines": all_lines,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=ROOT / "repertoire")
    ap.add_argument("--out", type=Path, default=ROOT / "site" / "data" / "lines.json")
    args = ap.parse_args()

    rep = Report()
    data = build(args.src, rep)
    for w in rep.warnings:
        print(w)
    for e in rep.errors:
        print(e, file=sys.stderr)
    if rep.errors:
        print(f"\n빌드 실패: 오류 {len(rep.errors)}개, 경고 {len(rep.warnings)}개", file=sys.stderr)
        sys.exit(1)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    n_lines = len(data["lines"])
    n_chap = sum(len(c["chapters"]) for c in data["courses"])
    print(f"빌드 성공: 코스 {len(data['courses'])}개, 챕터 {n_chap}개, 라인 {n_lines}개 → {args.out} (경고 {len(rep.warnings)}개)")


if __name__ == "__main__":
    main()
