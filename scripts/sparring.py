#!/usr/bin/env python3
"""엔드게임 스파링: 사람처럼 저항하는 엔진과 포지션을 둔다 (로컬 전용).

docs/endgame_training_program.md 1장의 설계:
  진실 판정(7기물 이하 테이블베이스, 그 이상 Stockfish) + 제안 엔진(Maia-3) + 저항 수준 p
  - 확률 p: 결과를 지키는 수 중 Maia가 가장 사람답다고 본 수
  - 1-p   : Maia가 원래 둘 수 (사람다운 실수)
  - 판마다 엔진 풀에서 무작위로 고르고 같은 엔진은 연속 2번까지만
  - 성공률 60~70%를 목표로 레이팅 R과 p를 자동 조절
두는 동안에는 정답을 알려주지 않는다. 끝난 뒤 결과가 바뀐 수를 보여준다.

실행: .venv/bin/python scripts/sparring.py  →  http://127.0.0.1:8790
기록: .cache/sparring_log.jsonl, 강도 상태: .cache/sparring_state.json
"""
import json
import random
import sys
import threading
import time
import uuid
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import chess
import chess.engine

sys.path.insert(0, str(Path(__file__).resolve().parent))
import human_eval as he  # noqa: E402  (테이블베이스 조회와 캐시)

ROOT = Path(__file__).resolve().parent.parent
PORT = 8790
LOG = ROOT / ".cache" / "sparring_log.jsonl"
STATE = ROOT / ".cache" / "sparring_state.json"
SF_PATH = ROOT / ".cache/stockfish/stockfish/stockfish-linux-x86-64-universal"
MAIA = str(ROOT / ".venv/bin/maia3-uci")

# 엔진 풀 (scripts/human_eval.py 검증 결과 기준)
POOL = {
    "maia5": {"label": "Maia-3 5M (사람다움·실수율이 사람과 가장 비슷)", "model": "5m", "temp": 0.0},
    "maia23": {"label": "Maia-3 23M (사람다운데 실수가 적음)", "model": "23m", "temp": 0.0},
    "maia5s": {"label": "Maia-3 5M 샘플링 (실수가 사람의 약 2배)", "model": "5m", "temp": 1.0},
}
WIN_CP = 250  # Stockfish 평가로 승·무·패를 나누는 기준 (센티폰)

LOCK = threading.Lock()
_engines: dict[str, chess.engine.SimpleEngine] = {}
SESSIONS: dict[str, dict] = {}


def engine(key: str) -> chess.engine.SimpleEngine:
    if key not in _engines:
        if key == "sf":
            e = chess.engine.SimpleEngine.popen_uci(str(SF_PATH))
            e.configure({"Threads": 4, "Hash": 256})
        else:
            c = POOL[key]
            e = chess.engine.SimpleEngine.popen_uci(
                [MAIA, "--model", c["model"], "--device", "cpu", "--temperature", str(c["temp"])], timeout=600)
        _engines[key] = e
    return _engines[key]


def load_state() -> dict:
    s = json.loads(STATE.read_text()) if STATE.exists() else {}
    # 시작: 사람 수준. p=0이면 Maia가 원래 둘 수를 그대로 둔다(실수율이 사람과 비슷, 강도 표 1-2a·calibrate).
    # R 1700 ≈ 체스닷컴 래피드 1400대를 Lichess 기준으로 대략 환산한 값 (정확한 환산 아님)
    s.setdefault("R", 1700)
    s.setdefault("p", 0.0)
    s.setdefault("recent", [])        # 최근 성공 여부
    s.setdefault("last_engines", [])  # 최근 엔진 (순환 규칙)
    return s


def save_state(s: dict):
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(s, ensure_ascii=False, indent=1))


def pick_engine(s: dict) -> str:
    keys = list(POOL)
    last = s["last_engines"][-2:]
    if len(last) == 2 and last[0] == last[1]:
        keys = [k for k in keys if k != last[0]]
    return random.choice(keys)


# ── 진실 판정: 2 = 승, 1 = 무, 0 = 패 (color 시점) ──
def level_of_position(board: chess.Board, color: chess.Color) -> int:
    if board.is_checkmate():
        return 0 if board.turn == color else 2
    if board.is_game_over(claim_draw=True):
        return 1
    if chess.popcount(board.occupied) <= 7:
        cat = he.tablebase(board.fen()).get("category")
        lv = {"win": 2, "loss": 0}.get(cat, 1)
        return lv if board.turn == color else 2 - lv
    info = engine("sf").analyse(board, chess.engine.Limit(depth=14))
    cp = info["score"].pov(color).score(mate_score=100000)
    return 2 if cp >= WIN_CP else 0 if cp <= -WIN_CP else 1


def move_levels(board: chess.Board, moves: list[chess.Move]) -> dict:
    """차례인 쪽 시점에서, 각 후보 수를 둔 뒤의 결과 등급."""
    color = board.turn
    out = {}
    if chess.popcount(board.occupied) <= 7:
        tb = {m["uci"]: m["category"] for m in he.tablebase(board.fen())["moves"]}
        for mv in moves:
            cat = tb.get(mv.uci())
            out[mv] = {"loss": 2, "win": 0}.get(cat, 1)  # 수 다음은 상대 차례
        return out
    for mv in moves:
        info = engine("sf").analyse(board, chess.engine.Limit(depth=12), root_moves=[mv])
        cp = info["score"].pov(color).score(mate_score=100000)
        out[mv] = 2 if cp >= WIN_CP else 0 if cp <= -WIN_CP else 1
    return out


def best_level(board: chess.Board) -> int:
    return level_of_position(board, board.turn)


def gives_material(board: chess.Board, mv: chess.Move) -> bool:
    """이 수 다음 상대가 공짜로 잡을 수 있는 내 기물·폰이 생기는가 (지켜지지 않은 것이 공격받음)."""
    b = board.copy()
    b.push(mv)
    me = board.turn
    for sq in chess.SquareSet(b.occupied_co[me]):
        if b.piece_type_at(sq) == chess.KING:
            continue
        if b.is_attacked_by(not me, sq) and not b.is_attacked_by(me, sq):
            return True
    return False


def opponent_move(sess: dict, board: chess.Board) -> tuple[chess.Move, str]:
    key, R, p = sess["engine"], sess["R"], sess["p"]
    e = engine(key)
    e.configure({"SelfElo": R, "OppoElo": R})
    ranked = [i["pv"][0] for i in e.analyse(board, chess.engine.Limit(nodes=1), multipv=5) if "pv" in i]
    natural = e.play(board, chess.engine.Limit(nodes=1)).move if POOL[key]["temp"] > 0 else ranked[0]
    if random.random() >= p:
        return natural, "사람다운 수"
    target = best_level(board)
    lv = move_levels(board, ranked)
    keep = [mv for mv in ranked if lv[mv] >= target]
    if target == 1 and keep:
        # 무승부 포지션에서 공격하는 쪽: 재료를 내주지 않는 수를 우선한다 (사람처럼 끝까지 승격을 노린다)
        safe = [mv for mv in keep if not gives_material(board, mv)]
        return (safe or keep)[0], "버티며 이기려는 수"
    if keep:
        return keep[0], "버티는 수"
    # Maia 상위 5수에 결과를 지키는 수가 없으면 진실 판정의 최선 수
    if chess.popcount(board.occupied) <= 7:
        tbm = [m for m in he.tablebase(board.fen())["moves"]]
        good = [m for m in tbm if {"loss": 2, "win": 0}.get(m["category"], 1) >= target]
        good.sort(key=lambda m: abs(m.get("dtm") or m.get("dtz") or 0), reverse=target < 2)
        return chess.Move.from_uci(good[0]["uci"]), "버티는 수(정답표)"
    return engine("sf").play(board, chess.engine.Limit(depth=14)).move, "버티는 수(엔진)"


def finish(sess: dict, board: chess.Board, reason: str) -> dict:
    my = sess["color"]
    if board.is_checkmate():
        final = 0 if board.turn == my else 2
    elif board.is_game_over(claim_draw=True):
        final = 1
    else:
        final = level_of_position(board, my)
    success = final >= sess["goal"]
    s = load_state()
    s["recent"] = (s["recent"] + [success])[-6:]
    # 3번 연속 성공 → 강하게, 2번 연속 실패 → 약하게
    if s["recent"][-3:] == [True] * 3:
        s["R"], s["p"] = min(2600, s["R"] + 100), min(0.98, round(s["p"] + 0.1, 2))
        s["recent"] = []
    elif s["recent"][-2:] == [False] * 2:
        s["R"], s["p"] = max(1100, s["R"] - 100), max(0.0, round(s["p"] - 0.1, 2))
        s["recent"] = []
    save_state(s)
    rec = {"time": time.strftime("%Y-%m-%d %H:%M"), "fen": sess["fen"], "name": sess["name"], "goal": sess["goal"],
           "side": "w" if my else "b", "engine": sess["engine"], "R": sess["R"], "p": sess["p"],
           "moves": [m.uci() for m in board.move_stack], "drops": sess["drops"], "final": final,
           "success": success, "reason": reason}
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    sess["over"] = True
    return {"over": True, "success": success, "final": final, "reason": reason, "drops": sess["drops"],
            "engine": POOL[sess["engine"]]["label"], "R": sess["R"], "p": sess["p"],
            "next": {"R": s["R"], "p": s["p"]}}


def game_over_reason(board: chess.Board) -> str | None:
    if board.is_checkmate():
        return "체크메이트"
    if board.is_stalemate():
        return "스테일메이트"
    if board.is_insufficient_material():
        return "메이트할 재료 없음"
    if board.can_claim_threefold_repetition():
        return "3회 반복"
    if board.can_claim_fifty_moves():
        return "50수 규칙"
    return None


def api_new(body: dict) -> dict:
    board = chess.Board(body["fen"])
    if not board.is_valid():
        raise ValueError("불가능한 포지션")
    s = load_state()
    key = body.get("engine") or pick_engine(s)
    s["last_engines"] = (s["last_engines"] + [key])[-4:]
    save_state(s)
    color = chess.WHITE if body.get("side", "w") == "w" else chess.BLACK
    sid = uuid.uuid4().hex[:12]
    sess = {"fen": board.fen(), "name": body.get("name", ""), "color": color, "goal": 2 if body.get("goal") == "win" else 1,
            "hold": int(body.get("hold", 30)), "engine": key, "R": s["R"], "p": s["p"], "drops": [], "over": False,
            "my_moves": 0}
    SESSIONS[sid] = sess
    sess["board"] = board
    out = {"sid": sid, "fen": board.fen(), "R": s["R"], "p": s["p"]}
    if board.turn != color:  # 상대부터
        with LOCK:
            out.update(reply(sess))
    return out


def reply(sess: dict) -> dict:
    board = sess["board"]
    r = game_over_reason(board)
    if r:
        return finish(sess, board, r)
    if sess["goal"] == 1 and sess["my_moves"] >= sess["hold"]:
        return finish(sess, board, f"{sess['my_moves']}수를 버팀")
    mv, why = opponent_move(sess, board)
    san = board.san(mv)
    board.push(mv)
    out = {"opp": mv.uci(), "opp_san": san, "fen": board.fen()}
    r = game_over_reason(board)
    if r:
        out.update(finish(sess, board, r))
    return out


def api_move(body: dict) -> dict:
    sess = SESSIONS[body["sid"]]
    if sess["over"]:
        raise ValueError("이미 끝난 판")
    board = sess["board"]
    mv = chess.Move.from_uci(body["uci"])
    if mv not in board.legal_moves:
        raise ValueError("둘 수 없는 수")
    with LOCK:
        before = best_level(board)
        after = move_levels(board, [mv])[mv]
        if after < before:  # 결과가 바뀐 수 (두는 동안에는 알리지 않는다)
            alt = None
            if chess.popcount(board.occupied) <= 7:
                good = [m for m in he.tablebase(board.fen())["moves"] if {"loss": 2, "win": 0}.get(m["category"], 1) >= before]
                alt = good[0]["san"] if good else None
            else:
                alt = board.san(engine("sf").play(board, chess.engine.Limit(depth=14)).move)
            sess["drops"].append({"ply": len(board.move_stack), "fen": board.fen(), "move": board.san(mv),
                                  "before": before, "after": after, "better": alt})
        board.push(mv)
        sess["my_moves"] += 1
        return reply(sess)


def api_stop(body: dict) -> dict:
    sess = SESSIONS[body["sid"]]
    with LOCK:
        return finish(sess, sess["board"], "중단")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(ROOT), **k)

    def translate_path(self, path):
        # 화면은 tools/sparring, 라이브러리와 데이터는 site/에서
        if path in ("/", "/index.html"):
            path = "/tools/sparring/index.html"
        elif path.startswith("/vendor/") or path.startswith("/data/") or path.startswith("/css/"):
            path = "/site" + path
        elif not path.startswith("/tools/sparring/"):
            path = "/tools/sparring" + path
        return super().translate_path(path)

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            fn = {"/api/new": api_new, "/api/move": api_move, "/api/stop": api_stop}[self.path]
            out, code = fn(body), 200
        except Exception as e:  # noqa: BLE001
            out, code = {"error": str(e)}, 400
        data = json.dumps(out, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"스파링: http://127.0.0.1:{PORT}  (Ctrl+C로 종료)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        he.save_tb()
        for e in _engines.values():
            e.quit()


if __name__ == "__main__":
    main()
