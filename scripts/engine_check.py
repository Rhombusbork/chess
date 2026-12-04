#!/usr/bin/env python3
"""레퍼토리 PGN을 Stockfish와 Lichess 데이터로 점검한다.

내 수마다:
  - 엔진 손실: 최선수 평가 - 내 수 평가 (내 시점, 센티폰). LOSS_FLAG 이상이면 표시.
  - 데이터: 내 수의 득점과, 같은 포지션에서 MIN_GAMES판 이상 둔 대안 중 득점이 가장 높은 수.
라인 끝 포지션의 평가도 함께 출력한다.

사용법: .venv/bin/python scripts/engine_check.py white_kia|black_french|black_kid [--depth 20]
결과는 .cache/engine.json에 캐시한다.
"""
import argparse
import json
import sys
from pathlib import Path

import chess
import chess.engine
import chess.pgn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import explore as ex  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SF = ROOT / ".cache/stockfish/stockfish/stockfish-linux-x86-64-universal"
CACHE = ROOT / ".cache/engine.json"
COLOR = {"white_kia": chess.WHITE, "black_french": chess.BLACK, "black_kid": chess.BLACK}
LOSS_FLAG = 30
MIN_GAMES = 2000
DATA_FLAG = 0.03

_cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}


def cp(score: chess.engine.PovScore, color: chess.Color) -> int:
    return score.pov(color).score(mate_score=10000)


def analyse(engine, board: chess.Board, depth: int, color: chess.Color) -> dict:
    """{'best': san, 'best_cp': int, 'moves': {san: cp}} (내 시점)."""
    key = f"{depth}|{board.fen()}"
    if key in _cache:
        return _cache[key]
    infos = engine.analyse(board, chess.engine.Limit(depth=depth), multipv=4)
    moves = {board.san(i["pv"][0]): cp(i["score"], color) for i in infos if "pv" in i}
    best = board.san(infos[0]["pv"][0])
    res = {"best": best, "best_cp": moves[best], "moves": moves}
    _cache[key] = res
    CACHE.write_text(json.dumps(_cache))
    return res


def move_cp(engine, board, move, depth, color, res) -> int:
    san = board.san(move)
    if san in res["moves"]:
        return res["moves"][san]
    key = f"{depth}|{board.fen()}|{san}"
    if key not in _cache:
        info = engine.analyse(board, chess.engine.Limit(depth=depth), root_moves=[move])
        _cache[key] = cp(info["score"], color)
        CACHE.write_text(json.dumps(_cache))
    return _cache[key]


def data_check(board, san, color):
    d = ex.query(board)
    rows = [(m["san"], ex.total(m), ex.score(m, color)) for m in d["moves"]]
    mine = next((r for r in rows if r[0] == san), None)
    alts = [r for r in rows if r[1] >= MIN_GAMES and r[0] != san]
    best_alt = max(alts, key=lambda r: r[2]) if alts else None
    return mine, best_alt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("course")
    ap.add_argument("--depth", type=int, default=20)
    args = ap.parse_args()
    color = COLOR[args.course]
    engine = chess.engine.SimpleEngine.popen_uci(str(SF))
    engine.configure({"Threads": 10, "Hash": 1024})
    seen = set()
    try:
        for path in sorted((ROOT / "repertoire" / args.course).glob("*.pgn")):
            with path.open(encoding="utf-8") as f:
                while (game := chess.pgn.read_game(f)) is not None:
                    board = game.board()
                    flags = []
                    for move in game.mainline_moves():
                        if board.turn == color and board.epd() not in seen:
                            seen.add(board.epd())
                            san = board.san(move)
                            res = analyse(engine, board, args.depth, color)
                            mine_cp = move_cp(engine, board, move, args.depth, color, res)
                            loss = res["best_cp"] - mine_cp
                            mine, alt = data_check(board, san, color)
                            tag = []
                            if loss >= LOSS_FLAG:
                                tag.append(f"엔진 -{loss}cp (최선 {res['best']} {res['best_cp']:+})")
                            if mine and alt and alt[2] - mine[2] >= DATA_FLAG and mine[1] >= MIN_GAMES:
                                tag.append(f"데이터 {mine[2]:.0%} < {alt[0]} {alt[2]:.0%}")
                            if tag:
                                num = f"{board.fullmove_number}{'.' if board.turn else '...'}"
                                flags.append(f"{num}{san} [{mine_cp:+}] " + " / ".join(tag))
                        board.push(move)
                    end = analyse(engine, board, args.depth, color)
                    print(f"{game.headers.get('Event')}\n   끝 평가(내 시점) {end['best_cp']:+}cp")
                    for fl in flags:
                        print("   ⚑ " + fl)
    finally:
        engine.quit()


if __name__ == "__main__":
    main()
