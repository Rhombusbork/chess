#!/usr/bin/env python3
"""내 Chess.com 대국의 엔드게임 분석.

scripts/endgame_stats.py와 같은 방법: 대국이 처음 7기물 이하가 되는 순간을 테이블베이스로 판정하고
실제 결과와 비교한다(내 시점). 사람 데이터(레이팅 1800~2200)와 같은 지표라 바로 비교할 수 있다.

  fetch   : Chess.com 공개 API로 월별 대국을 받아 .cache/chesscom/에 저장 (로컬 전용, git 제외)
  analyze : 7기물 진입 판정 → .cache/my_endgames.jsonl
  report  : 모듈별 전환율·무승부 유지율·구제율
  pick    : 내가 결과를 바꾼 포지션 → endgames/mine/*.pgn (계정 이름·링크는 넣지 않는다)

사용법: .venv/bin/python scripts/my_endgames.py fetch|analyze|report|pick [--user 이름]  (기본: .env의 CHESSCOM_USER) [--classes rapid,blitz]
"""
import argparse
import collections
import io
import json
import sys
import time
import urllib.request
from pathlib import Path

import chess
import chess.pgn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import endgame_stats as es  # noqa: E402
import human_eval as he  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "chesscom"
OUT = ROOT / ".cache" / "my_endgames.jsonl"
MINE = ROOT / "endgames" / "mine"
UA = {"User-Agent": "chess-study-tool/0.1"}


def default_user():
    """계정 이름은 공개 저장소에 두지 않고 .env의 CHESSCOM_USER에서 읽는다."""
    env = ROOT / ".env"
    for line in env.read_text().splitlines() if env.exists() else []:
        if line.startswith("CHESSCOM_USER="):
            return line.split("=", 1)[1].strip()
    return None


def get(url):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(10 * (i + 1))
                continue
            raise
    raise RuntimeError("요청 실패: " + url)


def fetch(user: str):
    CACHE.mkdir(parents=True, exist_ok=True)
    archives = get(f"https://api.chess.com/pub/player/{user}/games/archives")["archives"]
    this_month = time.strftime("%Y/%m")
    for url in archives:
        ym = url.rsplit("/", 2)[-2] + "-" + url.rsplit("/", 1)[-1]
        f = CACHE / f"{ym}.json"
        if f.exists() and not url.endswith(this_month):  # 지난 달은 바뀌지 않는다
            continue
        f.write_text(json.dumps(get(url)))
        time.sleep(0.5)
    print(f"{len(archives)}개월 → {CACHE}")


def analyze(user: str, classes: set):
    done = {json.loads(l)["url"] for l in OUT.read_text().splitlines()} if OUT.exists() else set()
    n_games = added = 0
    with OUT.open("a") as out:
        for f in sorted(CACHE.glob("*.json")):
            for g in json.loads(f.read_text()).get("games", []):
                if g.get("rules") != "chess" or g.get("time_class") not in classes or g.get("url") in done:
                    continue
                n_games += 1
                me_white = g["white"]["username"].lower() == user.lower()
                game = chess.pgn.read_game(io.StringIO(g.get("pgn", "")))
                if game is None:
                    continue
                board = game.board()
                entry, clock = None, None
                for node in game.mainline():
                    board.push(node.move)
                    if chess.popcount(board.occupied) <= 7:
                        entry = board.copy()
                        c = node.parent.clock() if node.parent else None  # 진입 직전 수를 둔 쪽의 남은 시간
                        clock = c
                        break
                if entry is None or entry.is_game_over():
                    continue
                cat = he.tablebase(entry.fen()).get("category")
                if cat not in ("win", "loss", "draw", "cursed-win", "blessed-loss"):
                    continue
                stm = {"win": 1, "loss": -1, "draw": 0, "cursed-win": 0, "blessed-loss": 0}[cat]
                tb_white = stm if entry.turn == chess.WHITE else -stm
                res = game.headers.get("Result")
                res_white = {"1-0": 1, "0-1": -1, "1/2-1/2": 0}.get(res)
                if res_white is None:
                    continue
                sign = 1 if me_white else -1
                sig, _ = es.signature(entry)
                term = game.headers.get("Termination", "")
                out.write(json.dumps({"url": g["url"], "date": game.headers.get("Date", ""), "class": g["time_class"],
                                      "fen": entry.fen(), "me": "w" if me_white else "b", "sig": sig,
                                      "module": es.module_of(sig, entry), "tb": tb_white * sign, "result": res_white * sign,
                                      "timeout": "time" in term.lower()}, ensure_ascii=False) + "\n")
                added += 1
                if added % 100 == 0:
                    out.flush()
                    print(f"  엔드게임 {added}개", file=sys.stderr)
    he.save_tb()
    print(f"분석: 새 대국 {n_games}판 중 7기물 엔드게임 {added}개 추가 → {OUT}")


def report(no_time: bool):
    rows = [json.loads(l) for l in OUT.read_text().splitlines()]
    if no_time:
        rows = [r for r in rows if not r["timeout"]]
    n = len(rows)

    def rate(sel, ok):
        s = [r for r in rows if sel(r)]
        k = sum(ok(r) for r in s)
        return f"{k / len(s):.0%} ({k}/{len(s)})" if s else "—"

    print(f"내 7기물 진입 엔드게임 {n}개{' (시간패 제외)' if no_time else ''}\n")
    print("| 구분 | 이기는 포지션 전환율 | 비기는 포지션 유지율 | 지는 포지션 구제율 |")
    print("|---|---|---|---|")
    print(f"| 전체 | {rate(lambda r: r['tb'] == 1, lambda r: r['result'] == 1)} | {rate(lambda r: r['tb'] == 0, lambda r: r['result'] >= 0)} "
          f"| {rate(lambda r: r['tb'] == -1, lambda r: r['result'] >= 0)} |")
    for cls in ("rapid", "blitz"):
        print(f"| {cls} | {rate(lambda r: r['class'] == cls and r['tb'] == 1, lambda r: r['result'] == 1)} "
              f"| {rate(lambda r: r['class'] == cls and r['tb'] == 0, lambda r: r['result'] >= 0)} "
              f"| {rate(lambda r: r['class'] == cls and r['tb'] == -1, lambda r: r['result'] >= 0)} |")
    print("\n### 모듈별 (잃은 결과 많은 순)\n")
    print("| 모듈 | 빈도 | 전환율 | 유지율 | 구제율 | 잃은 결과 |")
    print("|---|---|---|---|---|---|")
    g = collections.defaultdict(list)
    for r in rows:
        g[r["module"]].append(r)
    def lost(rs):
        return sum((r["tb"] == 1 and r["result"] < 1) or (r["tb"] == 0 and r["result"] < 0) for r in rs)
    for mod, rs in sorted(g.items(), key=lambda kv: -lost(kv[1])):
        def rr(sel, ok):
            s = [r for r in rs if sel(r)]
            return f"{sum(ok(r) for r in s) / len(s):.0%} ({sum(ok(r) for r in s)}/{len(s)})" if s else "—"
        print(f"| {mod} | {len(rs) / n:.0%} ({len(rs)}) | {rr(lambda r: r['tb'] == 1, lambda r: r['result'] == 1)} "
              f"| {rr(lambda r: r['tb'] == 0, lambda r: r['result'] >= 0)} | {rr(lambda r: r['tb'] == -1, lambda r: r['result'] >= 0)} "
              f"| {lost(rs) / n:.1%} |")


def pick(per_module: int):
    rows = [json.loads(l) for l in OUT.read_text().splitlines()]
    rows.sort(key=lambda r: (r["timeout"], r["date"]), reverse=False)
    rows = sorted(rows, key=lambda r: r["timeout"])  # 기술 실패 먼저
    picks = collections.defaultdict(list)
    for r in rows:
        mod = r["module"].split()[0]
        if len(picks[mod]) >= per_module:
            continue
        if r["tb"] == 1 and r["result"] < 1:
            goal = "win"
        elif r["tb"] == 0 and r["result"] < 0:
            goal = "draw"
        else:
            continue
        tb = he.tablebase(r["fen"])
        if goal == "win" and abs(tb.get("dtz") or 0) <= 4:
            continue
        picks[mod].append({**r, "goal": goal})
    MINE.mkdir(parents=True, exist_ok=True)
    for old in MINE.glob("*.pgn"):
        old.unlink()
    total = 0
    for mod, ps in sorted(picks.items()):
        if not ps:
            continue
        out = []
        for i, p in enumerate(ps, 1):
            ev = f"{mod}-M{i}: 내 대국 {p['sig']} — {'이기기' if p['goal'] == 'win' else '비기기'}"
            tags = [("Event", ev), ("Module", mod), ("Goal", p["goal"])] + ([("Side", "b")] if p["me"] == "b" else []) + [
                ("Topic", f"내 대국 ({p['sig']})"),
                ("Source", f"내 대국 ({p['date']}, {p['class']}{', 시간패' if p['timeout'] else ''})"),
                ("SetUp", "1"), ("FEN", p["fen"]), ("Result", "*")]
            what = "이기지 못했다" if p["goal"] == "win" else "졌다 (비길 수 있었다)"
            note = f"내 실전에서 이 포지션을 {what}. 정답표 상대로 다시 두고, 어느 수에서 결과가 바뀌었는지 찾아본다."
            out.append("\n".join(f'[{a} "{b}"]' for a, b in tags) + f"\n\n{{ {note} }} *\n")
        fname = f"M{mod[1:].zfill(2)}.pgn"
        (MINE / fname).write_text("\n".join(out), encoding="utf-8")
        total += len(ps)
        print(f"{mod}: {len(ps)}개 → endgames/mine/{fname}")
    he.save_tb()
    print(f"총 {total}개")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "analyze", "report", "pick"])
    ap.add_argument("--user", default=default_user())
    ap.add_argument("--classes", default="rapid,blitz")
    ap.add_argument("--no-time", action="store_true")
    ap.add_argument("--per-module", type=int, default=8)
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(a.user)
    elif a.cmd == "analyze":
        analyze(a.user, set(a.classes.split(",")))
    elif a.cmd == "report":
        report(a.no_time)
    else:
        pick(a.per_module)
