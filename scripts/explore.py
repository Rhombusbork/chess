#!/usr/bin/env python3
"""Lichess 오프닝 익스플로러로 레퍼토리 트리를 펼친다.

- 내 차례: 코스별 기본 셋업(SETUP)에서 아직 안 둔 첫 번째 합법수를 둔다.
  OVERRIDES에 포지션(SAN 수순)이 있으면 그 수를 둔다. 셋업이 끝나면 '결정 지점'으로 보고한다.
- 상대 차례: 빈도순으로 누적 COVER까지 펼친다. 도달 확률이 MIN_REACH 미만이면 자른다.

사용법: .venv/bin/python scripts/explore.py kia|french|kid
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "explorer.json"
SPEEDS = "ultraBullet,bullet,blitz,rapid,classical,correspondence"
RATINGS = "2000,2200,2500"
COVER = 0.85
MIN_REACH = 0.02

COURSES = {
    # 이름: (내 색, 시작 수순, 기본 셋업)
    "kia": (chess.WHITE, [], ["Nf3", "g3", "Bg2", "O-O", "d3", "Nbd2", "e4"]),
    "french": (chess.BLACK, ["e4"], ["e6", "d5"]),
    "kid": (chess.BLACK, ["d4"], ["Nf6", "g6", "Bg7", "d6", "O-O"]),
}
OVERRIDES: dict[str, str] = {}  # "1.Nf3 d5 2.g3" 형식 키 → 내 수


def token() -> str:
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith("LICHESS_TOKEN="):
            return line.split("=", 1)[1].strip()
    raise SystemExit(".env에 LICHESS_TOKEN 없음")


_cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}


def query(board: chess.Board) -> dict:
    fen = board.fen()
    key = f"{SPEEDS}|{RATINGS}|{fen}"
    if key in _cache:
        return _cache[key]
    url = "https://explorer.lichess.ovh/lichess?" + urllib.parse.urlencode(
        {"variant": "standard", "speeds": SPEEDS, "ratings": RATINGS, "fen": fen,
         "moves": 12, "topGames": 0, "recentGames": 0})
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token()}", "User-Agent": "repertoire-explorer/0.1"})
    while True:
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)
            break
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print("  (429, 60초 대기)", file=sys.stderr)
                time.sleep(60)
                continue
            raise
    time.sleep(1.0)
    _cache[key] = data
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(_cache))
    return data


def total(m: dict) -> int:
    return m["white"] + m["draws"] + m["black"]


def score(m: dict, color: chess.Color) -> float:
    n = total(m)
    w = m["white"] if color == chess.WHITE else m["black"]
    return (w + 0.5 * m["draws"]) / n if n else 0.0


def seq_str(board: chess.Board) -> str:
    tmp = chess.Board()
    parts = []
    for mv in board.move_stack:
        if tmp.turn == chess.WHITE:
            parts.append(f"{tmp.fullmove_number}.{tmp.san(mv)}")
        else:
            parts.append(tmp.san(mv))
        tmp.push(mv)
    return " ".join(parts)


def explore(course: str):
    my_color, start, setup = COURSES[course]
    board = chess.Board()
    for s in start:
        board.push_san(s)
    decisions = []
    lines = []

    def rec(board: chess.Board, reach: float, played: set, depth: int):
        indent = "  " * depth
        key = seq_str(board)
        if board.turn == my_color:
            san = OVERRIDES.get(key)
            if san is None:
                for s in setup:
                    if s in played:
                        continue
                    try:
                        board.parse_san(s)
                        san = s
                        break
                    except ValueError:
                        continue
            if san is None:
                data = query(board)
                n = total(data)
                cands = [(m["san"], total(m) / n, score(m, my_color)) for m in data["moves"][:5]] if n else []
                decisions.append((reach, key, cands))
                lines.append(f"{indent}◆ 결정 [{reach:.1%}] " +
                             ", ".join(f"{s} {f:.0%}(득점 {sc:.0%})" for s, f, sc in cands))
                return
            board.push_san(san)
            rec(board, reach, played | {san}, depth)
            board.pop()
            return
        data = query(board)
        n = total(data)
        if n == 0:
            return
        cum = 0.0
        for m in data["moves"]:
            f = total(m) / n
            r = reach * f
            if cum >= COVER or r < MIN_REACH:
                break
            cum += f
            lines.append(f"{indent}{seq_str(board)} … {m['san']}  [{f:.0%} / 도달 {r:.1%}]")
            board.push_uci(m["uci"])
            rec(board, r, played, depth + 1)
            board.pop()

    rec(board, 1.0, set(), 0)
    print("\n".join(lines))
    print("\n== 결정 지점 (도달 확률순) ==")
    for reach, key, cands in sorted(decisions, reverse=True):
        print(f"[{reach:.1%}] {key}")
        print("     DB에서 내 쪽 수: " + ", ".join(f"{s} {f:.0%}(득점 {sc:.0%})" for s, f, sc in cands))


if __name__ == "__main__":
    explore(sys.argv[1])
