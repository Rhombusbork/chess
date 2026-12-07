"""수순 바꾸기(트랜스포지션) 허용 범위 계산. build_data.py(CI)와 build_flex.py(로컬 엔진)가 같이 쓴다.

원칙: 목표 포지션에 결국 도달하면 된다.
  - 내 수끼리만 순서를 바꾼다. 상대 수는 라인의 순서와 수 그대로 둔다.
  - 내 j번째 수는 j-(WINDOW-1) ~ j+(WINDOW-1)번째 차례 사이에 둘 수 있다.
  - 고정(순서 바꾸기 금지): 처음 FIXED_PREFIX수, 잡는 수, 체크, 상대의 잡기·체크 직후의 수,
    주석에 [%fix]를 쓴 수.
  - 상대 수가 불법이 되거나, 같은 수들을 다 뒀는데 메인 라인과 포지션이 다르면 그 순서는 버린다.
  - 메인 라인 밖의 포지션(내 수 직후)은 verdict(epd, ply)가 True여야 한다(엔진 판정).
"""
import chess

WINDOW = 3        # 한 수가 앞뒤로 최대 2차례까지 이동
FIXED_PREFIX = 3  # 처음 3수(Nf3 g3 Bg2 / …Nf6 …g6 …Bg7)는 고정


def pinned_turns(moves: list[dict], fixed_prefix: int = FIXED_PREFIX) -> set[int]:
    """고정되는 내 수의 차례 번호(0부터). moves: {"uci", "mine", "fix"}."""
    board = chess.Board()
    pins, t, prev_forcing = set(), 0, False
    for m in moves:
        mv = chess.Move.from_uci(m["uci"])
        forcing = board.is_capture(mv) or board.gives_check(mv)
        if m["mine"]:
            if t < fixed_prefix or forcing or prev_forcing or m.get("fix"):
                pins.add(t)
            t += 1
        prev_forcing = forcing
        board.push(mv)
    return pins


def enumerate_flex(moves: list[dict], verdict=None, window: int = WINDOW, fixed_prefix: int = FIXED_PREFIX):
    """반환: (flex, requests)
    flex: {메인 밖 포지션이거나 정답이 둘 이상인 포지션의 epd: [둘 수 있는 내 수의 ply 인덱스, ...]}
    requests: {메인 밖 epd(상대 차례): (ply, 같은 ply의 메인 epd)} — 엔진 판정 대상
    """
    n = len(moves)
    mine_plies = [i for i, m in enumerate(moves) if m["mine"]]
    turn_of = {p: t for t, p in enumerate(mine_plies)}
    pins = pinned_turns(moves, fixed_prefix)
    ucis = [chess.Move.from_uci(m["uci"]) for m in moves]

    main = [chess.Board()]
    for mv in ucis:
        b = main[-1].copy(stack=False)
        b.push(mv)
        main.append(b)
    main_epd = [b.epd() for b in main]

    requests, memo, edges = {}, {}, {}

    def viable(ply: int, played: frozenset, board: chess.Board) -> bool:
        epd = board.epd()
        key = (ply, played, epd)
        if key in memo:
            return memo[key]
        memo[key] = False  # 순환 방지(실제로는 생기지 않음)
        k = len(played)
        on_main = played == frozenset(range(k))
        if on_main and epd != main_epd[ply]:
            return False  # 같은 수들을 뒀는데 포지션이 다르다
        if ply == n:
            memo[key] = on_main and k == len(mine_plies)
            return memo[key]
        if not moves[ply]["mine"]:
            mv = ucis[ply]
            if mv not in board.legal_moves:
                return False
            b = board.copy(stack=False)
            b.push(mv)
            memo[key] = viable(ply + 1, played, b)
            return memo[key]
        t = turn_of[ply]
        if any(j not in played and j < t - (window - 1) for j in range(len(mine_plies))):
            return False  # 너무 늦게 미룬 수가 있다
        if t in pins:
            cands = [t] if t not in played else []
        else:
            cands = [j for j in range(max(0, t - window + 1), min(len(mine_plies), t + window))
                     if j not in played and (j == t or j not in pins)]
        ok = []
        for j in cands:
            mv = ucis[mine_plies[j]]
            if mv not in board.legal_moves:
                continue
            b = board.copy(stack=False)
            b.push(mv)
            np = played | {j}
            child_main = np == frozenset(range(len(np)))
            if not child_main:
                requests.setdefault(b.epd(), (ply + 1, main_epd[ply + 1]))
                if verdict is not None and not verdict(b.epd(), ply + 1):
                    continue
            if viable(ply + 1, np, b):
                ok.append(mine_plies[j])
        if ok:
            prev = edges.setdefault(epd, [])
            for p in ok:
                if p not in prev:
                    prev.append(p)
        memo[key] = bool(ok)
        return memo[key]

    viable(0, frozenset(), main[0])
    flex = {}
    for epd, plies in edges.items():
        is_main_pos = epd in main_epd
        if not is_main_pos or len(plies) > 1:
            flex[epd] = sorted(plies)
    return flex, requests
