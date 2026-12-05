"""엔드게임 지식 레슨 파서 (endgames/lessons/*.md).

레슨 파일 형식
--------------
    ---
    id: G2
    group: 쥐어짜기 · 이기는 쪽
    title: 두 약점의 원칙
    rule: 한 줄 규칙
    sources: 출처1 | 출처2
    ---
    마크다운 본문 (##, ###, -, 1., >, **굵게**)

    ```board
    [FEN "..."]
    { 보드 설명(캡션) }
    1. Kd4 { 수 설명 } Kd6 2. e5? { '?'를 붙인 수는 결과를 바꾸는 수로 검증된다 } ...
    ```

    ```practice
    [FEN "..."]
    [Goal "win"]
    [Side "w"]
    [Event "연습 제목"]
    { 방법 한 줄 }
    ```

- board: 수를 한 칸씩 넘겨 보는 예시. 합법수 검사는 빌드에서, 수의 정확성 검사는 scripts/verify_lessons.py에서.
- practice: 엔드게임 트레이너에서 직접 둬 보는 포지션(7기물 이하, 테이블베이스 채점).
  build_endgames.py가 레슨 id를 모듈로 삼아 endgames.json에 넣는다.
"""
import hashlib
import html
import io
import re
from pathlib import Path

import chess
import chess.pgn

ROOT = Path(__file__).resolve().parent.parent
LESSONS = ROOT / "endgames" / "lessons"
BLOCK = re.compile(r"^```(board|practice)\s*\n(.*?)^```\s*$", re.S | re.M)


def position_id(board: chess.Board, side: str, goal: str) -> str:
    key = f"{board.epd()}|{side}|{goal}"
    return "eg-" + hashlib.sha1(key.encode()).hexdigest()[:10]


def read_game(text: str) -> chess.pgn.Game:
    pgn = text.strip()
    if "[SetUp" not in pgn:
        pgn = '[SetUp "1"]\n' + pgn
    if not re.search(r"(\*|1-0|0-1|1/2-1/2)\s*$", pgn):
        pgn += " *"
    g = chess.pgn.read_game(io.StringIO(pgn))
    if g is None:
        raise ValueError("PGN을 읽지 못함")
    if g.errors:
        raise ValueError(f"PGN 오류: {g.errors[0]}")
    return g


def inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    s = re.sub(r"\[(.+?)\]\((https?://[^)]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
    return s


def md_to_html(md: str) -> str:
    out, para, lst, table = [], [], None, []

    def flush_table():
        nonlocal table
        if table:
            rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in table
                    if not re.match(r"^\s*\|?\s*:?-{3,}", r)]
            head, body = rows[0], rows[1:]
            out.append("<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body)
                       + "</tbody></table>")
            table = []

    def flush():
        nonlocal para, lst
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para = []
        if lst:
            out.append(f"</{lst}>")
            lst = None

    for raw in md.splitlines():
        line = raw.rstrip()
        if line.lstrip().startswith("|"):
            flush()
            table.append(line)
            continue
        flush_table()
        if not line.strip():
            flush()
            continue
        if m := re.match(r"^(#{2,4})\s+(.*)", line):
            flush()
            n = len(m.group(1))
            out.append(f"<h{n + 1}>{inline(m.group(2))}</h{n + 1}>")
        elif m := re.match(r"^\s*([-*]|\d+\.)\s+(.*)", line):
            if para:
                out.append("<p>" + inline(" ".join(para)) + "</p>")
                para = []
            kind = "ol" if m.group(1)[0].isdigit() else "ul"
            if lst != kind:
                if lst:
                    out.append(f"</{lst}>")
                out.append(f"<{kind}>")
                lst = kind
            out.append(f"<li>{inline(m.group(2))}</li>")
        elif line.startswith(">"):
            flush()
            out.append(f"<blockquote>{inline(line.lstrip('> '))}</blockquote>")
        elif lst and raw.startswith("  "):
            out[-1] = out[-1][:-5] + " " + inline(line.strip()) + "</li>"
        else:
            if lst:
                out.append(f"</{lst}>")
                lst = None
            para.append(line.strip())
    flush_table()
    flush()
    return "\n".join(out)


def parse_board(text: str) -> dict:
    g = read_game(text)
    b = g.board()
    if not b.is_valid():
        raise ValueError(f"불가능한 포지션 (status {b.status()})")
    moves = []
    for node in g.mainline():
        moves.append({"san": node.san() + "".join({1: "!", 2: "?", 3: "!!", 4: "??", 5: "!?", 6: "?!"}.get(n, "") for n in node.nags),
                      "uci": node.move.uci(), "fen": node.board().fen(), "comment": (node.comment or "").strip(),
                      "bad": bool(node.nags & {2, 4, 6})})
    return {"type": "board", "fen": b.fen(), "caption": (g.comment or "").strip(), "moves": moves,
            "orientation": g.headers.get("Orientation", "white" if b.turn else "black")}


def parse_practice(text: str, lesson: dict, k: int):
    g = read_game(text)
    b = g.board()
    if not b.is_valid():
        raise ValueError(f"불가능한 포지션 (status {b.status()})")
    goal, side = g.headers.get("Goal"), g.headers.get("Side", "w")
    if goal not in ("win", "draw") or side not in ("w", "b"):
        raise ValueError("Goal(win|draw) 또는 Side(w|b) 값 오류")
    if chess.popcount(b.occupied) > 7:
        raise ValueError("연습 포지션은 7기물 이하여야 한다(테이블베이스 채점)")
    ev = g.headers.get("Event", "?")
    name = ev if ev != "?" else f"{lesson['title']} 연습 {k}"
    pos = {"name": f"{lesson['id']}-{k}: {name}", "module": lesson["id"], "fen": b.fen(), "goal": goal, "side": side,
           "topic": lesson["title"], "source": g.headers.get("Source", "지식 레슨"),
           "method": (g.comment or "").strip(), "pieces": chess.popcount(b.occupied)}
    return position_id(b, side, goal), pos, g


def parse_lesson(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        raise ValueError("머리말(--- ... ---)이 없음")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    for k in ("id", "group", "title", "rule"):
        if not meta.get(k):
            raise ValueError(f"머리말에 {k}가 없음")
    lesson = {"id": meta["id"], "group": meta["group"],
              "ideas": [x.strip() for x in meta.get("ideas", "").split(",") if x.strip()], "title": meta["title"], "rule": meta["rule"],
              "order": float(meta.get("order", 99)),
              "sources": [s.strip() for s in meta.get("sources", "").split("|") if s.strip()],
              "file": str(path.relative_to(ROOT)), "blocks": [], "practice": {}}
    body, pos, k = text[m.end():], 0, 0
    for bm in BLOCK.finditer(body):
        if bm.start() > pos:
            lesson["blocks"].append({"type": "html", "html": md_to_html(body[pos:bm.start()])})
        kind, content = bm.group(1), bm.group(2)
        n = body[:bm.start()].count("\n") + m.group(0).count("\n") + 1
        try:
            if kind == "board":
                lesson["blocks"].append(parse_board(content))
            else:
                k += 1
                pid, p, _ = parse_practice(content, lesson, k)
                lesson["practice"][pid] = p
                lesson["blocks"].append({"type": "practice", "id": pid, "name": p["name"], "goal": p["goal"],
                                         "side": p["side"], "fen": p["fen"], "method": p["method"]})
        except ValueError as e:
            raise ValueError(f"{n}행 {kind} 블록: {e}") from None
        pos = bm.end()
    if pos < len(body):
        lesson["blocks"].append({"type": "html", "html": md_to_html(body[pos:])})
    return lesson


def parse_ideas():
    """endgames/lessons/_ideas.md: '## 기호 | 이름 | 한 줄' 다음에 마크다운 본문."""
    path = LESSONS / "_ideas.md"
    if not path.exists():
        return []
    ideas = []
    for chunk in re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.M)[1:]:
        head, _, body = chunk.partition("\n")
        parts = [x.strip() for x in head.split("|")]
        if len(parts) != 3:
            raise ValueError(f"_ideas.md 머리 형식 오류: {head}")
        ideas.append({"id": parts[0], "name": parts[1], "rule": parts[2], "html": md_to_html(body)})
    return ideas


def lesson_paths():
    return [p for p in sorted(LESSONS.glob("*.md")) if not p.name.startswith("_") and p.name.lower() != "readme.md"]


def all_lessons():
    """(레슨 목록, 오류 목록)"""
    lessons, errors = [], []
    try:
        known = {i["id"] for i in parse_ideas()}
    except ValueError as e:
        return [], [str(e)]
    for path in lesson_paths():
        try:
            l = parse_lesson(path)
            bad = [x for x in l["ideas"] if x not in known]
            if bad:
                raise ValueError(f"모르는 아이디어 {bad} (_ideas.md에 정의)")
            lessons.append(l)
        except ValueError as e:
            errors.append(f"{path.relative_to(ROOT)}: {e}")
    lessons.sort(key=lambda l: (l["order"], l["id"]))
    return lessons, errors


def practice_games():
    """verify_endgames.py용: (레슨 id, 연습 제목, chess.pgn.Game)"""
    for path in lesson_paths():
        try:
            lesson = parse_lesson(path)
        except ValueError:
            continue
        body = path.read_text(encoding="utf-8")
        k = 0
        for bm in BLOCK.finditer(body):
            if bm.group(1) == "practice":
                k += 1
                _, p, g = parse_practice(bm.group(2), lesson, k)
                g.headers["Event"] = p["name"]
                yield g
