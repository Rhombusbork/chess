"""flex_lib 규칙 테스트 (엔진 없이: 모든 메인 밖 포지션을 허용하는 verdict로)."""
import sys
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from flex_lib import enumerate_flex  # noqa: E402


def line(sans, white=True):
    b, out = chess.Board(), []
    for s in sans.split():
        mv = b.parse_san(s)
        out.append({"uci": mv.uci(), "mine": b.turn == (chess.WHITE if white else chess.BLACK)})
        b.push(mv)
    return out


def accepted_at(moves, flex, ply):
    b = chess.Board()
    for m in moves[:ply]:
        b.push_uci(m["uci"])
    return {moves[p]["uci"] for p in flex.get(b.epd(), [ply])}


fails = 0


def check(name, cond):
    global fails
    print(("ok   " if cond else "FAIL ") + name)
    fails += not cond


mv = line("Nf3 Nf6 g3 g6 Bg2 Bg7 d3 O-O O-O d6 e4 e5")
flex, _ = enumerate_flex(mv, lambda e, p: True)
check("4.d3 자리에서 O-O도 정답", {"d2d3", "e1g1"} <= accepted_at(mv, flex, 6))
check("처음 3수 고정 (2.g3 자리에 Bg2 불가)", accepted_at(mv, flex, 2) == {"g2g3"})
flex_no, _ = enumerate_flex(mv, lambda e, p: False)
check("엔진이 거부하면 메인 순서만", accepted_at(mv, flex_no, 6) == {"d2d3"})

mv = line("Nf3 d5 g3 Nf6 Bg2 c5 O-O Nc6 d4 cxd4 Nxd4 e5 Nxc6 bxc6 c4")
flex, _ = enumerate_flex(mv, lambda e, p: True)
check("잡는 수와 그 응수는 고정", accepted_at(mv, flex, 10) == {"f3d4"} and accepted_at(mv, flex, 12) == {"d4c6"})

mv = line("Nf3 Nf6 g3 g6 Bg2 Bg7 d3 O-O O-O d6")
mv[6]["fix"] = True
flex, _ = enumerate_flex(mv, lambda e, p: True)
check("[%fix] 수는 고정", accepted_at(mv, flex, 6) == {"d2d3"})
sys.exit(1 if fails else 0)
