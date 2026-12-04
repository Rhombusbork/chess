#!/usr/bin/env python3
"""실제 사람 대국에서 엔드게임 유형별 빈도와 결과 손실을 잰다.

대국이 처음으로 7기물 이하가 되는 순간(테이블베이스 진입)의 포지션을 테이블베이스로 판정하고,
실제 대국 결과와 비교한다.
  - 판정 '승'인데 그 쪽이 못 이김  → 전환 실패 (그라인드 기회 손실)
  - 판정 '무'인데 승부가 남         → 수비 실패
  - 판정 '패'인데 지지 않음         → 스윈들 성공
재료 유형(예: KRP-KR)별로 모으고, 이론 모듈(T1~T11)에 대응시킨다.

사용법:
  .venv/bin/python scripts/endgame_stats.py collect --n 4000   # 엔드게임 n개 수집 (DB 스트리밍 + 테이블베이스)
  .venv/bin/python scripts/endgame_stats.py report             # 표 출력
"""
import argparse
import collections
import io
import json
import sys
import urllib.request
from pathlib import Path

import chess
import chess.pgn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import human_eval as he  # noqa: E402  (DB 주소, 레이팅 범위, 테이블베이스 캐시 공유)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / ".cache" / "endgame_entries.jsonl"
VAL = {chess.QUEEN: 9, chess.ROOK: 5, chess.BISHOP: 3, chess.KNIGHT: 3, chess.PAWN: 1}
SYM = {chess.QUEEN: "Q", chess.ROOK: "R", chess.BISHOP: "B", chess.KNIGHT: "N", chess.PAWN: "P"}


def side_sig(b: chess.Board, color: chess.Color) -> tuple[str, int]:
    s, v = "K", 0
    for pt in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN):
        n = len(b.pieces(pt, color))
        s += SYM[pt] * n
        v += VAL[pt] * n
    return s, v


def signature(b: chess.Board):
    """재료가 많은 쪽을 앞에 둔 서명과 그 쪽 색."""
    (ws, wv), (bs, bv) = side_sig(b, chess.WHITE), side_sig(b, chess.BLACK)
    if (wv, len(ws)) >= (bv, len(bs)):
        return f"{ws}-{bs}", chess.WHITE
    return f"{bs}-{ws}", chess.BLACK


def bishops_colors(b: chess.Board):
    wb = [chess.square_file(s) + chess.square_rank(s) & 1 for s in b.pieces(chess.BISHOP, chess.WHITE)]
    bb = [chess.square_file(s) + chess.square_rank(s) & 1 for s in b.pieces(chess.BISHOP, chess.BLACK)]
    if len(wb) == 1 and len(bb) == 1:
        return "same" if wb[0] == bb[0] else "opposite"
    return None


def module_of(sig: str, b: chess.Board) -> str:
    a, d = sig.split("-")
    pa, pd = a.count("P"), d.count("P")
    na, nd = a.replace("P", ""), d.replace("P", "")  # 폰 뺀 기물
    if d == "K" and pa == 0:
        return "T1 기본 메이트"
    if na == "K" and nd == "K":
        return "T3 킹+폰" if pa + pd <= 1 else "T8 폰 엔드게임"
    if nd == "K" and pd == 0 and na in ("KB", "KN") and pa >= 1:
        return "T4 마이너 대 폰"
    if na in ("KB", "KN") and nd == "K":
        return "T4 마이너 대 폰"
    if na == "KR" and nd == "K":
        return "T5 룩 대 폰" if pa == 0 else "T5 룩 대 폰"
    if na == "KR" and nd == "KR":
        if pa == 1 and pd == 0:
            return "T6 룩 핵심 (R+P 대 R)"
        return "T9 룩 심화"
    if na == "KQ" and nd == "K":
        return "T7 퀸 대 폰"
    if na in ("KB", "KN") and nd in ("KB", "KN"):
        bc = bishops_colors(b)
        if bc == "opposite":
            return "T10 비숍 (다른 색)"
        if bc == "same":
            return "T10 비숍 (같은 색)"
        if na != nd:
            return "T10 비숍 대 나이트"
        return "T10 나이트 엔드게임"
    if na == "KBB" or na == "KBN":
        return "T1 기본 메이트"
    if na == "KQ" and nd == "KQ":
        return "T11 퀸 엔드게임"
    return "T11 기타 재료"


def collect(n_target: int):
    import zstandard
    req = urllib.request.Request(he.DB_URL, headers=he.UA)
    resp = urllib.request.urlopen(req, timeout=60)
    text = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(resp), encoding="utf-8", errors="replace")
    done = set()
    if OUT.exists():
        done = {json.loads(l)["site"] for l in OUT.read_text().splitlines()}
    f = OUT.open("a")
    found = len(done)
    games = eligible = 0
    import re as _re
    hdr = _re.compile(r'^\[(\w+) "(.*)"\]')

    def raw_games():
        """원문 PGN을 대국 단위로 (헤더 dict, 원문) 내보낸다."""
        heads, lines, in_moves = {}, [], False
        for line in text:
            if line.startswith("[Event ") and in_moves:
                yield heads, "".join(lines)
                heads, lines, in_moves = {}, [], False
            m = hdr.match(line)
            if m:
                heads[m[1]] = m[2]
            elif line.strip():
                in_moves = True
            lines.append(line)
        if lines:
            yield heads, "".join(lines)

    for h, raw in raw_games():
        if found >= n_target:
            break
        games += 1
        try:
            we, be = int(h.get("WhiteElo", 0)), int(h.get("BlackElo", 0))
        except ValueError:
            continue
        if not (he.RMIN <= we <= he.RMAX and he.RMIN <= be <= he.RMAX):
            continue
        ev = h.get("Event", "")
        if "Bullet" in ev or "Correspondence" in ev or h.get("Result") not in ("1-0", "0-1", "1/2-1/2"):
            continue
        game = chess.pgn.read_game(io.StringIO(raw))
        if game is None:
            continue
        h = game.headers
        eligible += 1
        if h.get("Site") in done:
            continue
        board = game.board()
        entry = None
        for mv in game.mainline_moves():
            board.push(mv)
            if chess.popcount(board.occupied) <= 7:
                entry = board.copy()
                break
        if entry is None or entry.is_game_over():
            continue
        tb = he.tablebase(entry.fen())
        cat = tb.get("category")
        if cat not in ("win", "loss", "draw", "cursed-win", "blessed-loss"):
            continue
        # 테이블베이스 판정을 백 시점으로 (cursed·blessed는 실전상 무승부로 본다)
        stm = {"win": 1, "loss": -1, "draw": 0, "cursed-win": 0, "blessed-loss": 0}[cat]
        tb_white = stm if entry.turn == chess.WHITE else -stm
        res_white = {"1-0": 1, "0-1": -1, "1/2-1/2": 0}[h["Result"]]
        sig, strong = signature(entry)
        sign = 1 if strong == chess.WHITE else -1
        rec = {"site": h.get("Site"), "sig": sig, "module": module_of(sig, entry), "fen": entry.fen(),
               "tb": tb_white * sign, "result": res_white * sign,  # 재료가 많은 쪽 시점
               "termination": h.get("Termination", ""), "event": ev}
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
        found += 1
        if found % 200 == 0:
            print(f"  엔드게임 {found}/{n_target} (대국 {games:,}판 읽음, 대상 {eligible:,}판)", file=sys.stderr)
    f.close()
    resp.close()
    he.save_tb()
    print(f"수집 완료: 엔드게임 {found}개 (대국 {games:,}판 읽음, 대상 {eligible:,}판) → {OUT}")


def report(exclude_time=False):
    rows = [json.loads(l) for l in OUT.read_text().splitlines()]
    if exclude_time:
        rows = [r for r in rows if r["termination"] != "Time forfeit"]
    n = len(rows)
    print(f"7기물 이하 진입 엔드게임 {n}개 (레이팅 {he.RMIN}~{he.RMAX}, 블리츠 이상"
          f"{', 시간패 제외' if exclude_time else ''})\n")

    def agg(key):
        g = collections.defaultdict(lambda: {"n": 0, "win": 0, "win_ok": 0, "draw": 0, "draw_ok": 0, "loss": 0, "loss_saved": 0})
        for r in rows:
            s = g[r[key]]
            s["n"] += 1
            if r["tb"] == 1:
                s["win"] += 1
                s["win_ok"] += r["result"] == 1
            elif r["tb"] == 0:
                s["draw"] += 1
                s["draw_ok"] += r["result"] == 0
            else:
                s["loss"] += 1
                s["loss_saved"] += r["result"] >= 0
        return g

    def pct(a, b):
        return f"{a / b:.0%} ({a}/{b})" if b else "—"

    for key, title, top in (("module", "모듈별", 99), ("sig", "재료 유형별 (상위 25)", 25)):
        g = agg(key)
        print(f"### {title}\n")
        print("| 유형 | 빈도 | 이기는 포지션 전환율 | 비기는 포지션 무승부 유지율 | 지는 포지션 구제율 | 잃은 결과 |")
        print("|---|---|---|---|---|---|")
        for k, s in sorted(g.items(), key=lambda kv: -kv[1]["n"])[:top]:
            lost = (s["win"] - s["win_ok"]) + (s["draw"] - s["draw_ok"])
            print(f"| {k} | {s['n'] / n:.1%} ({s['n']}) | {pct(s['win_ok'], s['win'])} | {pct(s['draw_ok'], s['draw'])} "
                  f"| {pct(s['loss_saved'], s['loss'])} | {lost / n:.1%} |")
        print()
    print("'잃은 결과' = 전체 엔드게임 중, 이 유형에서 이길 것을 못 이기거나 비길 것을 진 경우의 비율. 우선순위 지표.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["collect", "report"])
    ap.add_argument("--n", type=int, default=4000)
    ap.add_argument("--no-time", action="store_true", help="시간패 대국 제외")
    a = ap.parse_args()
    collect(a.n) if a.cmd == "collect" else report(a.no_time)
