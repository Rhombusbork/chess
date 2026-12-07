#!/usr/bin/env python3
"""수순 바꾸기 엔진 판정 (로컬 전용, Stockfish 필요) → repertoire/flex_verdicts.json

레퍼토리 라인마다 내 수끼리 순서를 바꾼 경로(flex_lib.py 규칙)를 펼치고,
메인 라인 밖 포지션(내 수 직후, 상대 차례)을 Stockfish로 평가한다.
같은 ply의 메인 라인 포지션보다 THRESH 센티폰 넘게 나쁘면 그 순서는 허용하지 않는다.
결과 파일은 커밋한다. CI의 build_data.py는 엔진 없이 이 파일만 읽는다.

PGN을 고친 뒤 한 번 돌리면 된다(평가는 .cache/engine.json에 캐시되어 두 번째부터 빠름).
사용법: .venv/bin/python scripts/build_flex.py [--depth 16] [--thresh 40]
"""
import argparse
import json
import sys
from pathlib import Path

import chess
import chess.engine

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_data as bd  # noqa: E402
import flex_lib  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SF = ROOT / ".cache/stockfish/stockfish/stockfish-linux-x86-64-universal"
CACHE = ROOT / ".cache/engine.json"
OUT = ROOT / "repertoire/flex_verdicts.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--depth", type=int, default=16)
    ap.add_argument("--thresh", type=int, default=40)
    args = ap.parse_args()

    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    engine = chess.engine.SimpleEngine.popen_uci(str(SF))
    engine.configure({"Threads": 10, "Hash": 1024})

    def evaluate(epd: str, color: chess.Color) -> int:
        key = f"flex{args.depth}|{epd}"
        if key not in cache:
            b = chess.Board()
            b.set_epd(epd)
            info = engine.analyse(b, chess.engine.Limit(depth=args.depth))
            cache[key] = info["score"].white().score(mate_score=10000)
        v = cache[key]
        return v if color == chess.WHITE else -v

    verdicts, rep = {}, bd.Report()
    try:
        for folder, (cname, color_s, _) in bd.COURSES.items():
            color = chess.WHITE if color_s == "w" else chess.BLACK
            n_req = n_bad = 0
            for path in sorted((ROOT / "repertoire" / folder).glob("*.pgn")):
                lines, _ = bd.parse_file(path, folder, color_s, rep)
                for ln in lines:
                    if ln.get("flex_off"):
                        continue
                    _, reqs = flex_lib.enumerate_flex(ln["moves"])
                    for epd, (ply, ref) in reqs.items():
                        if epd in verdicts:
                            continue
                        cp, ref_cp = evaluate(epd, color), evaluate(ref, color)
                        ok = cp >= ref_cp - args.thresh
                        verdicts[epd] = {"cp": cp, "ref": ref_cp, "ok": ok}
                        n_req += 1
                        n_bad += not ok
                CACHE.write_text(json.dumps(cache))
            print(f"{cname}: 메인 밖 포지션 {n_req}개 평가, 거부 {n_bad}개")
    finally:
        engine.quit()
        CACHE.write_text(json.dumps(cache))
    OUT.write_text(json.dumps(dict(sorted(verdicts.items())), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"→ {OUT.relative_to(ROOT)} ({len(verdicts)}개)")


if __name__ == "__main__":
    main()
