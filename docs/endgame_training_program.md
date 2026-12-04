# 엔드게임 훈련 프로그램 (상세 계획)

> 구조: 이론 엔드게임 + 쥐어짜내기 기술 (구조 A/B/C 엔드게임은 3단계)
> 상위 문서: `docs/endgame_project.md` (방향, 조사 정리, 트레이너 명세)
> 상태: **계획 (2026-12-04)**. 실행 전에 6장의 결정 사항을 정한다.

> **원칙 (2026-12-04)**: 엔드게임은 최대한 **실제 사람 데이터**를 바탕으로 진행한다. 우선순위는 실제 대국의 빈도와 사람 실수율로, 연습 포지션은 실제 대국에서, 연습 상대 엔진은 사람 수와 비교해 검증한 것으로 정한다. 엔진·테이블베이스는 정답 판정용이다(CLAUDE.md 2장 7번).

---

## 0. 한눈에 보기

| 단계 | 이름 | 내용 | 주 교재 | 끝나는 기준 |
|---|---|---|---|---|
| 0 | 준비·진단 | 도구 만들기, 엔진 풀 보정, 시작 테스트 | — | 도구가 돌아가고 내 수준을 안다 |
| **1** | **이론 (메인)** | 모듈 T1~T11, 7기물 이하 이론을 철저히 | Silman Part 1~6, de la Villa | 모든 모듈 통과 기준 달성 |
| 2 | 쥐어짜내기 기술 | 그라인드 G1~G7, 수비 D1~D7 | Shereshevsky, Carlsen·Howell, Smerdon, Silman Part 8 | 기술별 전환율·세이브율 목표 |
| 3 | 구조 엔드게임 | 내 레퍼토리(A/B/C)에서 이어지는 엔드게임 | 내 게임, 레퍼토리 plan.md | 별도 계획 |
| 상시 | 유지 | 지난 모듈 간격 반복, 내 실전 엔드게임 복기 | — | — |

**설계 원칙**
1. **이론 먼저, 철저히.** 2단계의 그라인드와 수비는 이론 지식(이기는 포지션, 비기는 포지션)을 목표로 삼아 움직인다.
2. **기술 하나에 모듈 하나.** 모듈마다 한 줄 규칙, 기준 포지션, 연습 방식, 통과 기준을 둔다.
3. **양쪽 색으로.** 같은 포지션을 이기는 쪽과 비기는 쪽(또는 지는 쪽)으로 모두 둔다.
4. **저항하는 상대와 직접 둔다.** 분석은 둔 다음에 한다(Dvoretsky 방식).
5. **측정한다.** 포지션별 성공 여부, 기술별 전환율과 세이브율, 어느 엔진 상대였는지를 기록한다.

---

## 1. 엔진 풀: 훈련마다 다른 "사람 같은" 엔진

### 1-1. 평가
**좋은 생각이다.** 이유는 세 가지다.
- **한 엔진의 버릇에 적응하는 것을 막는다.** 엔진 하나와만 두면 그 엔진이 자주 하는 실수에 맞춘 습관이 생긴다. 실전 상대는 매번 다르다.
- **실수의 종류가 다양해진다.** 엔진마다 "약해지는 방식"이 다르다(신경망 확률, 무작위 약화, 성격 설정 등). 여러 종류의 실수에 대응하는 연습이 된다.
- **강도 조절 폭이 넓어진다.** 엔진마다 강점이 다르다.

**주의할 점**
- **"사람 같다"는 주장은 엔진마다 근거가 다르다.** Maia 계열은 사람 수 예측을 학습했다는 연구 근거가 있다. 나머지(성격 설정, 약화 모드)는 대부분 사용자 평가다. 그래서 **0단계에서 직접 보정**한다(1-4).
- 엔드게임에서 얼마나 사람다운지는 어느 엔진도 확인된 자료가 없다. `[확인 필요]`
- 설치와 관리 비용이 든다. 처음에는 2~3개로 시작하고 늘린다.

### 1-2. 후보
| 엔진 | 약해지는 방식 | 근거 | 범위 | 메모 |
|---|---|---|---|---|
| **테이블베이스** (Lichess API) | 약해지지 않음. 완벽한 수비, 까다로운 수비 모드 | 수학적 정답 | 7기물 이하 | 1단계의 기본 상대. 브라우저에서 바로 호출 가능 확인함 |
| **Maia-3** | 레이팅을 정하면 그 레이팅의 사람 수를 예측 | 연구 논문, 오픈소스 | 600~2600 | **주력 후보.** Python 로컬 UCI, ONNX 있음 |
| Maia-1 | 레이팅별 별도 신경망(lc0, 탐색 1노드) | 연구 논문 | 1100~1900 | lc0 바이너리 필요. Maia-3와 실수 양상이 다를 수 있다 |
| Maia-2 | 레이팅 조건 신경망(전용 런타임) | 연구 논문 | 넓음 | Maia-3로 대체될 가능성. 필요하면 추가 |
| Stockfish (Skill Level / UCI_Elo) | 약한 수를 확률적으로 섞음 | 공식 문서 | 넓음 | 사람답지 않다는 평. **대조군**으로만 쓴다 |
| Rodent IV, MadChess, Komodo 등 | 성격 설정, 약화 모드 | 포럼 평가 | 엔진별 | "사람의 실수를 흉내 낸다"는 평이 있다. 라이선스·설치 가능 여부 `[확인 필요]` |

### 1-2a. 사람다움 검증 결과 (2026-12-05, `scripts/human_eval.py`)
Lichess 공개 DB(2026-10), 양쪽 레이팅 1800~2200, 남은 시간 20초 이상인 수. 7기물 이하 400포지션과 8~12기물(퀸 없음) 400포지션. 레이팅은 Maia에 실제로 둔 사람의 레이팅을 넣었다.

| 엔진 | 사람 수 일치 (≤7기물) | 사람 수 일치 (8~12기물) | 실수율 (≤7기물, 테이블베이스) |
|---|---|---|---|
| **사람 (기준)** | — | — | **2.2%** (9/400) |
| **Maia-3 5M, argmax** | **67.5%** | **62.0%** | **2.5%** |
| Maia-3 23M, argmax | 68.0% | 62.7% | 1.2% |
| Maia-3 5M, 확률 샘플링(T=1) | 55.8% | 47.5% | 4.8% |
| Maia-3 23M, 확률 샘플링(T=1) | 61.0% | 52.5% | 4.0% |
| Stockfish 최강 (깊이 16) | 44.2% | 46.2% | 0.0% |
| Stockfish Skill 10 (0.1초) | 35.2% | 36.0% | 0.2% |
| Stockfish Skill 3 (0.1초) | 29.8% | 32.0% | 3.2% |

**결론**
- **Maia-3는 사람 수를 Stockfish보다 훨씬 잘 맞힌다**(약 68% 대 44%). **5M argmax는 실수율도 사람과 거의 같다.** → 엔진 풀의 기본 상대.
- 23M argmax는 같은 사람다움에 실수가 적다 → "강한 사람" 상대. 확률 샘플링은 실수가 사람의 약 2배 → "실수 많은 사람" 상대(그라인드 입문용).
- **Stockfish 약화 모드는 약할수록 사람과 덜 비슷하다.** 실수는 늘지만 사람이 실수하는 곳과 다른 곳에서 한다. 엔진 풀에서는 대조군으로만 쓴다.
- 한계: 실수 건수가 9~19건이라 표본이 작다. Temperature 0~1 사이 값과 레이팅 구간별(1600·2400) 검증은 더 해야 한다.

### 1-3. 공통 포장: "진실 + 제안 엔진 + 저항 수준"
어떤 엔진이든 같은 틀로 감싼다. 그래야 엔진을 바꿔도 훈련 규칙이 같다.

1. **제안 엔진**(풀에서 뽑은 엔진)이 수를 제안한다. Maia 계열은 수마다 확률을 준다.
2. **진실 판정**: 7기물 이하는 테이블베이스, 그 이상은 Stockfish가 각 후보 수의 결과(승·무·패 유지 여부, 평가 변화)를 판정한다.
3. **저항 수준 p**: 확률 p로 "결과를 지키는 수 중 제안 엔진이 가장 선호하는 수"를 둔다. 나머지 확률로는 제안 엔진의 수를 그대로 둔다(사람다운 실수).
4. **포기 금지**: 지는 쪽은 절대 포기하지 않고, 결과가 같다면 가장 오래 버티는 수를 고른다.
5. **기록**: 엔진 이름, 레이팅 R, 저항 수준 p, 포지션, 결과를 모두 남긴다.

### 1-4. 보정과 순환 규칙
- **사람 데이터로 검증 (먼저)**: `scripts/human_eval.py`로 실제 사람 대국 포지션에서 엔진의 **사람 수 일치율**과 **실수율**(사람의 실수율과 비교)을 잰다. 기준을 못 넘는 엔진은 풀에서 뺀다.
- **0단계 보정**: 엔진마다 시험 포지션 20개(이기는 포지션과 비기는 포지션 반반)를 테이블베이스 기준으로 두게 한다. 엔진·R·p 조합마다 **결과를 지키는 비율**을 잰다. 이걸로 "강도 표"를 만든다.
- **순환**: 훈련 한 번마다 풀에서 엔진을 무작위로 뽑는다. 같은 엔진은 연속 2회까지만 쓴다.
- **강도 자동 조절**: 모듈마다 내 성공률을 60~70%로 유지하도록 R과 p를 올리거나 내린다. 3번 연속 성공하면 한 단계 올리고, 2번 연속 실패하면 한 단계 내린다.
- **통과 조건에 엔진 다양성 포함**: 모듈을 통과하려면 **서로 다른 엔진 2개 이상** 상대로 기준을 넘어야 한다.

---

## 2. 연습 방식 (모든 모듈 공통)

| 코드 | 이름 | 상대 | 목표 | 쓰는 곳 |
|---|---|---|---|---|
| L | 학습 | 없음 | 해설을 보며 정답 수를 따라 둔다 | 모듈 시작 |
| C | 변환 | 테이블베이스 최선 수비 | 이기는 포지션을 이긴다. **최단 수의 1.5배 안에** 이기면 만점 | 1단계 |
| G | 그라인드 | 까다로운 수비 또는 엔진 풀 | 이기는 포지션을 이긴다. 정답이 하나뿐인 순간을 버틴다 | 1·2단계 |
| H | 수비 | 까다로운 공격 또는 엔진 풀 | 비기는 포지션을 비긴다 | 1·2단계 |
| S | 스윈들 | 엔진 풀(p < 1) | **지는 포지션**에서 비기거나 이긴다. 상대에게 문제를 계속 낸다 | 2단계 |
| X | 색 바꾸기 | 위와 같음 | 방금 둔 포지션을 반대 색으로 다시 둔다 | 전부 |
| T | 테스트 | 책의 테스트 | 시간을 재고 푼다(Silman 「Tests and Solutions」, de la Villa 「Basic Test」·「Final Test」, Smerdon 테스트) | 모듈·단계 끝 |

- **시계**: C·G·H·S는 시계를 쓴다. 처음에는 넉넉하게(포지션당 10분 + 수당 10초), 통과 뒤에는 짧게(3분 + 2초) 다시 한다. 실전의 시간 압박에서도 방법이 나오는지 보는 것이다.
- **둔 뒤 분석**: 결과가 바뀐 수를 테이블베이스·엔진으로 찾고, 왜 그 수를 뒀는지 한 줄로 적는다.
- **간격 반복**: 포지션 단위로 1일 → 3일 → 1주 → 2주 → 1개월. 실패하면 1일로 돌아간다.

**통과 기준 (모듈)**
- 모듈의 모든 기준 포지션을 **양쪽 색으로** 성공한다.
- 최근 10회 시도 성공률 80% 이상.
- 서로 다른 상대(테이블베이스 모드 또는 엔진) 2개 이상.
- 책 테스트에서 80% 이상.

---

## 3. 1단계: 이론 모듈 (메인)

순서는 **Silman 『Complete Endgame Course』의 레이팅 구간**을 기본으로 하되, **실제 대국 데이터로 조정한다.** 레이팅 1800~2200 대국에서 각 모듈의 엔드게임이 나오는 빈도와 사람 실수율(테이블베이스 기준)을 재서, 자주 나오고 자주 틀리는 모듈을 앞당기고 비중을 늘린다. 같은 주제의 **de la Villa 『100 Endgames You Must Know』 장**을 함께 묶는다. 각 모듈은 "한 줄 규칙"으로 시작하고 ⚠️ 암기 구간으로 관리한다.

> 장 이름은 Library of Congress 목차(출간 전 자료라 인쇄본과 조금 다를 수 있음)와 출판사 목차를 따랐다.

| 모듈 | 주제 | Silman | de la Villa | 한 줄 규칙 (예) | 주 연습 |
|---|---|---|---|---|---|
| **T1** 기본 메이트 | 계단·상자 기법, 스테일메이트 경계, 메이트 가능한 재료, 마이너 대 퀸 | Part 1 「Overkill Mates」(Staircase, Box), 「Stalemate Alert!」 / Part 2 「What Can (or Cannot) Mate」, 「Minor Piece vs. Queen」 | 「Basic endings」 | 킹을 상자에 가두고 상자를 줄인다. 줄일 때마다 스테일메이트를 확인한다 | L, C |
| **T2** 킹과 대립 | 킹 사용, 대립, 룩 폰 무승부 | Part 2 「Understanding the King」(Use Your King!, Opposition, Rook-Pawns) / Part 3 「Beyond Basic Opposition」 | 「Basic endings」 | 폰 앞에서 대립을 잡는 쪽이 이긴다. 룩 폰은 구석만 잡으면 비긴다 | C, H, X |
| **T3** 킹+폰 대 킹 완성 | 킹이 폰 앞 1칸·2칸, 핵심 칸, 정사각형, 겹폰, 룩 폰 스테일메이트, 바깥 통과폰 | Part 3 「King and Pawn Endgames」, 「Fox in the Chicken Coop」, 「The Deep Freeze」 / Part 4 「King and Pawn Endgames」 6개 절 | 「Pawn endings」 일부 | 폰 앞 두 칸에 킹이 서면 항상 이긴다. 정사각형 안에 들어가면 잡는다 | C, H, X, T |
| **T4** 마이너 대 폰 | 비숍 대 폰, 나이트 대 폰, 잘못된 비숍 + 룩 폰, 나이트 + 6·7랭크 룩 폰, 다른 색 비숍 | Part 3 「Minor Piece vs. a Lone Pawn」 / Part 4 「Minor Piece Endgames」 | 「Knight vs. Pawn」 | 나이트는 폰 앞 칸을 지키면 버틴다. 룩 폰과 잘못된 색 비숍은 구석을 잡으면 비긴다 | C, H, X |
| **T5** 룩 대 폰 | 킹 차단, 룩 대 폰 1개·2개 | Part 3 「Rook vs. Lone Pawn」 | 「Rook vs. Pawn」, 「Rook vs. 2 Pawns」 | 킹을 차단하면 이긴다. 폰 쪽 킹이 폰 옆에 붙으면 비길 수 있다 | C, H, X |
| **T6** 룩 엔드게임 핵심 ⚠️ | **루세나**, **필리도르**(수동 룩, 순수 필리도르), 킹을 멀리 차단 | Part 4 「Rook Endgames」 | 「Rook + Pawn vs. Rook」 | 루세나는 룩으로 다리를 놓는다. 필리도르는 3랭크에서 기다리다 폰이 오면 뒤에서 체크한다 | C, G, H, X, T |
| **T7** 퀸 대 폰 | 6랭크·7랭크 폰, 이기는 폰과 비기는 폰 | Part 4 「Queen vs. King and Pawn」 / Part 6 「Queen Endgames」(룩 폰·비숍 폰의 속임수 승리) | 「Queen vs. Pawn」 | 체크와 핀으로 킹을 폰 앞으로 몰아 시간을 번다. a·c·f·h 폰은 스테일메이트 무승부를 조심한다 | C, H, X |
| **T8** 폰 엔드게임 심화 | 2폰 대 킹, 전술 폭탄(브레이크스루), **삼각 기동**, 우회(outflanking), 이상한 경주, 폰 대 폰 | Part 5 「King and Pawn Endgames」 / Part 6 「King and Pawn Endgame」 | 「Pawn endings」 | 대립을 잃으면 삼각 기동으로 템포를 바꾼다. 경주는 끝까지 센다 | C, G, H, X, T |
| **T9** 룩 엔드게임 심화 | 룩 + 연결 2폰 대 룩, 7랭크, 룩 폰 루세나, 7랭크 폰 앞의 룩, 4·5랭크 폰 | Part 5 「Rook Endings」 / Part 6 「Rook Endgames」 | 「Rook + two Pawns vs. Rook」 | 룩은 통과폰 뒤에. 7랭크 룩은 폰 두 개 값이다 | C, G, H, X |
| **T10** 비숍 엔드게임 | 두 비숍 메이트, 다른 색 비숍(두 폰 지고도 비김, 연결 통과폰 대 비숍), 같은 색 비숍 + 폰, 비숍 대 나이트 1폰, 비숍 우위 요새 | Part 5 「Minor Piece Endgames」 / Part 6 「Minor Piece Endgames」 | 「Same-coloured bishops」, 「Opposite-coloured bishops」, 「Bishop vs. Knight」 | 다른 색 비숍은 폰을 막는 대각선 하나면 비긴다. 같은 색 비숍은 폰이 지나갈 대각선을 끊는다 | C, G, H, X |
| **T11** 기타 재료 | 룩 대 마이너, 퀸 대 룩 등 | — | 「Other material relations」 | (책 확인 후 작성) | C, H |

- **T1~T7이 Silman Part 1~4(레이팅 1599까지)**, T8~T10이 Part 5~6(1600~1999)이다. 내 수준(체스닷컴 래피드 1400)에서 **Part 1~6까지를 "철저히"의 범위**로 잡는다.
- Silman **Part 7(2000~2199)**의 룩 엔드게임(한쪽 날개의 룩+2 대 룩+1 등)과 같은 색 비숍, 퀸 봉쇄는 기물이 7개를 넘는 것이 많다. **2단계와 함께 엔진으로 연습한다.**
- 각 모듈 끝에 Silman의 해당 Part 「Tests and Solutions」를 푼다. 1단계 끝에 de la Villa 「Final Test」를 푼다.

---

### 3-1. de la Villa 『100 Endgames You Must Know』 대응표 (출판사 공식 샘플의 목차 기준, 6판 2023)
이론 모듈마다 de la Villa의 해당 엔드게임 번호를 붙인다. **포지션은 책에서 옮기지 않고**, 같은 주제를 실제 대국 데이터나 직접 만든 포지션(테이블베이스 검증)으로 연습한다.

| 모듈 | de la Villa 엔드게임 |
|---|---|
| T1 기본 메이트 | 14 나이트 메이트(K+N 관련), 93 비숍+나이트 메이트 |
| T2·T3 킹과 폰 | 1 정사각형 규칙, 2 6랭크 폰, 3 핵심 칸, 4 룩 폰(수비 킹이 앞에), 5 강한 쪽 킹 가두기 |
| T4 마이너 대 폰 | 10~15 나이트 대 폰(7랭크 폰, 나이트 폰, 6·7랭크 룩 폰, 나이트의 "바보 칸") |
| T5 룩 대 폰 | 21~29 (세기, 3랭크에서 차단된 수비 킹, 폰 뒤의 강한 킹, 폰 앞의 룩, 룩 폰 밀기, 폰이 룩을 이기는 경우) · 30~32 룩 대 2폰 |
| T6 룩 엔드게임 핵심 | 52 필리도르, 53 루세나(다리), 54 긴 쪽 수비, 55 나이트 폰 1랭크 수비, 56 클링–호르비츠 수비, 57~64 차단(파일·랭크), 65~68 7랭크 폰, **66 바쿠라 방어** |
| T7 퀸 대 폰 | 16 7랭크 폰, 17 룩 폰, 18 비숍 폰, 19 자주 나오는 속임수, 20 퀸 대 퀸 |
| T8 폰 엔드게임 심화 | 77~92 (겹폰, 고립폰, 막힌 폰의 핵심 칸, 인접 파일 폰, 통과폰과 킹의 이중 목적 기동, **86 삼각 기동**, 보호 통과폰, 먼 통과폰, 킹이 멀 때 브레이크스루) |
| T9 룩 엔드게임 심화 | 69~76 룩+2폰 대 룩 (중앙 폰, 나이트 폰, 막힌 연결 폰, 바쿠라 방어 대 2폰 등) |
| T10 비숍·나이트 | 33~36 같은 색 비숍(B+P 대 B), 37~40 비숍 대 나이트 1폰, 41~51 **다른 색 비숍(B+2P 대 B)** |
| T11 기타 재료 | 6~9 룩 대 비숍·나이트(잘못된 구석, 맞는 구석, 가장자리), 94~98 룩 대 비숍(코크런 방어, 2랭크 방어), 99~100 퀸 대 룩+폰 |

- 시험: 2장 「Basic Test」(엔드게임 1~9 뒤), 14장 「Final Test」.
- 저자는 5장 서두에서 **룩 엔드게임이 실전에서 가장 흔하고 가장 복잡하며**, 많은 룩 엔드게임이 결국 룩 대 폰으로 넘어간다고 강조한다. 이 저장소의 실제 대국 데이터에서도 룩 엔드게임(KRPP-KRP 등)이 가장 흔한 유형에 속한다.

---

## 4. 2단계: 쥐어짜내기 기술 모듈

> Shereshevsky의 엔드게임 전략 장 구성은 『The Shereshevsky Method』(NIC 공식 샘플 목차) 2부 「Endgame Strategy」로 확인했다: 킹 중앙화 → 폰의 역할 → 교환의 문제 → 도식적 사고 → 서두르지 마라! → 두 약점의 원칙. 『Endgame Strategy』 단행본은 판본마다 장 이름이 조금 다르다.
>
> **칼센의 그라인드 3단계** (『Grind Like a Grandmaster』 1장): "처음에는 무승부로 충분한 수가 열 개, 그다음엔 세 개, 그다음엔 하나뿐." 그리고 이 책의 정의로 그라인드는 이기는 포지션을 이기는 것뿐 아니라 **비기는 포지션을 이기고, 지는 포지션을 비기는 것**까지 포함한다. 트레이너의 "까다로운 상대"(내 정답 수가 가장 적게 남는 수를 고름)가 이 원리를 기계로 재현한다.

### 4-1. 그라인드 (이기는 쪽)
| 모듈 | 기술 | 주 교재 | 한 줄 규칙 | 연습 |
|---|---|---|---|---|
| **G1** | 킹 중앙화, 킹은 싸우는 기물 | Shereshevsky 1장 「Centralization of the king」 / Silman Part 8 「The King is a Fighting Piece!」 | 엔드게임에 들어가면 가장 먼저 킹을 중앙으로 | G, X |
| **G2** | **두 약점의 원칙** | Shereshevsky 「The principle of two weaknesses」 / Silman Part 8 같은 제목 | 약점 하나는 지킨다. 반대쪽에 두 번째 약점을 만들어 수비를 가른다 | G, X |
| **G3** | **서두르지 않기**, 고양이와 쥐 | Shereshevsky 「Do not hurry」 / Silman Part 8 「Cat and Mouse」 / Carlsen·Howell 7장 「Tiring out your opponent」 | 결정적인 수 전에 모든 기물을 최선의 칸으로. 상대가 지칠 때까지 문제를 낸다 | G(긴 시계), X |
| **G4** | 교환의 문제, 우위의 변환 | Shereshevsky 「The problem of exchanging」 / Carlsen·Howell 8장 「Transformation of advantage types」 | 이기는 엔드게임으로 넘어가는 교환만 한다. 우위의 종류를 바꿀 때를 안다 | G, X |
| **G5** | 작은 우위 쌓기, 도식적 사고 | Carlsen·Howell 3장 「Accumulating small advantages」 / Shereshevsky 「schematic thinking」 | 수 단위가 아니라 "목표 배치"를 먼저 그리고 그쪽으로 기물을 옮긴다 | G |
| **G6** | 무승부를 승리로, 그라인더끼리의 그라인드 | Carlsen·Howell 4장 「Outgrinding fellow grinders」, 5장 「Turning draws into wins」 | 동등한 엔드게임에서도 위험 없이 문제를 낼 수 있는 쪽을 고른다 | G, S(공격 쪽) |
| **G7** | 폰의 역할, 통과폰 | Shereshevsky 「pawn roles」 / Silman Part 8 「Queen and Pawn Endgames (Passed Pawns Rule!)」 | 통과폰은 밀어야 한다. 폰은 상대 비숍 색 칸에 고정시키지 않는다 | G, X |

### 4-2. 수비 (지는 쪽)
| 모듈 | 기술 | 주 교재 | 한 줄 규칙 | 연습 |
|---|---|---|---|---|
| **D1** | **요새** | Smerdon Part IV 「fortresses」 / Silman Part 6 「Fortresses in Bishop-up Endgames」 / 1단계 T4·T6·T10의 비기는 포지션 | 상대가 들어올 칸을 막으면 재료가 적어도 비긴다 | H, X |
| **D2** | 스테일메이트와 퍼페추얼 | Smerdon Part IV 「stalemate」, 「perpetual check」 | 지는 쪽은 킹을 구석에, 기물을 내줄 준비를 한다 | S |
| **D3** | **무승부로 단순화** | Smerdon Part IV 「endgames」 / 1단계 이론 전체 | 이론적으로 비기는 엔드게임(필리도르, 다른 색 비숍, 폰 없는 엔드게임)으로 교환한다 | H, S |
| **D4** | 능동적 수비와 반격 | Markos(ChessBase 「The Winning Academy」) / Soltis 『The Art of Defence in Chess』 | 수동적으로 버티기보다 룩을 활동적으로 두고 반격을 만든다 | H, S |
| **D5** | 열세 포지션 버티기, 수비 그라인드 | Shereshevsky 「Defending inferior positions」 / Carlsen·Howell 6장 「Defensive grinding: saving the half-point」 | 약점을 줄이고, 유일한 수를 찾고, 시간을 끈다 | H, S |
| **D6** | **스윈들 4유형** + 사람 상대 (Smerdon 3부 10~14장, 「창턱 매달리기」 예: 상대가 뻔한 승리 수에 달려드는 순간을 노린다) | Smerdon Part II·III: 조급함 → 트로이 목마, 오만 → 미끼 함정, 두려움 → 광폭 공격, 통제 강박 → 창턱 매달리기(Window-Ledging), 그리고 「Play the Player」 | 상대의 심리적 약점에 맞는 함정을 고른다 | S |
| **D7** | 스윈들 모드 진입 시점, 마음가짐 | Smerdon 1장 「When to enter 'Swindle Mode'」, 2부 6~9장(「The Swindler's Mind」, 「Grit」(끈기), 「Optimism」(낙관), 「Training Your Mind」) | 정상 수비로 비길 수 없다고 판단되면 위험을 감수하는 수비로 바꾼다. 포기하지 않는다 | S |

### 4-3. 기술 모듈의 진행 (모듈 하나당)
1. **개념 카드**: 한 줄 규칙 + 체크리스트 3~5개를 쓴다(예: G2 "첫 약점 고정 → 상대 기물 묶기 → 반대쪽 돌파 → 킹 진입").
2. **명국**: 교재의 해당 장에서 2~3판. 대국자 정보는 책에 나온 그대로만 적는다.
3. **포지션 세트 8~12개**: **실제 사람 대국**(Lichess 공개 DB에서 그 기술이 필요했던 포지션, 특히 사람이 결과를 바꾼 포지션)과 **내 실전 게임**에서 먼저 고르고, 교재 예제로 보충한다. 각 포지션에 "이 기술이 필요한 이유"를 한 줄로 단다.
4. **둬 보기**: 엔진 풀 상대로 G·H·S, 그리고 X(색 바꾸기). 시계를 쓴다.
5. **분석과 반복**: 결과가 바뀐 수를 찾고, 실패한 포지션을 반복 목록에 넣는다.
6. **통과**: 최근 10회 전환율(그라인드) 또는 세이브율(수비) **60% 이상**을 서로 다른 엔진 2개 이상 상대로 달성한다. 기술 모듈은 이론보다 어려우므로 기준을 낮게 잡는다.

---

## 5. 운영

### 5-1. 주간 리듬 (예시, 시간 예산을 정하면 고친다)
| 요일 | 1단계 기간 | 2단계 기간 |
|---|---|---|
| 3일 | 새 이론 모듈(L → C·H) 30~45분 | 기술 모듈(G·H·S) 30~45분 |
| 1일 | 반복(간격 반복 대상) + 색 바꾸기 | 이론 반복(유지) |
| 1일 | 책 테스트 또는 내 실전 엔드게임 복기 | 내 실전 복기 + 스윈들·그라인드 명국 |

- 1단계 동안에도 **기술 모듈 G1(킹 중앙화)**과 **D3(무승부로 단순화)**는 가볍게 같이 한다. 이론 포지션을 두면서 바로 연결되기 때문이다.

### 5-2. 진단과 평가
- **시작 진단(0단계)**: Silman Part 1~6의 테스트를 풀고, 각 모듈 대표 포지션 1개씩을 테이블베이스 상대로 둔다. 이미 아는 모듈은 반복 목록으로만 넣고 넘어간다.
- **단계 끝 평가**: 1단계 끝에 de la Villa 「Final Test」, 2단계 끝에 Smerdon 테스트.
- **실전 지표 (월 1회)**: 내 Lichess·Chess.com 게임에서 엔드게임 **전환율**(엔진상 이기는 엔드게임을 이긴 비율)과 **세이브율**(비기는 엔드게임을 지키고, 지는 엔드게임을 구한 비율)을 계산한다. 계정 이름이 필요하다.

### 5-3. 데이터와 저작권
- 포지션은 `endgames/` 폴더에 PGN(FEN 태그)으로 저장한다. 태그 예: `[Module "T6"]`, `[Goal "win"]`, `[Source "Silman Part 4: The Lucena Position"]`.
- **이 저장소는 공개 저장소다.** 이론 포지션(루세나 등)은 표준 지식이라 괜찮다. 하지만 **책의 해설 문장이나 연습 문제 세트를 그대로 옮기지 않는다.** FEN, 출처(책·장 이름), 내가 쓴 한 줄 규칙만 저장한다. 책 연습 문제 묶음이 필요하면 로컬 전용 폴더(`.gitignore`)에 둔다.

---

## 6. 만들어야 할 것 (구현 순서)

| 순서 | 무엇 | 상태 (2026-12-05) | 위치 |
|---|---|---|---|
| A | 사람 데이터 분석: 유형별 빈도·결과 손실 | 🔄 4000개 판정 중 (DB 2개월) | `scripts/endgame_stats.py` |
| 1 | 이론 포지션 T1~T7 | ✅ 20개, 테이블베이스 검증 | `endgames/T0*.pgn` |
| 1+ | 실제 대국 포지션 (사람이 결과를 바꾼 곳) | ✅ 1차 29개 (A 완료 후 갱신) | `endgames/real/`, `scripts/pick_real_positions.py` |
| 1+ | 이론 포지션 T8~T11 | ⏳ A 결과로 우선순위를 정한 뒤 | — |
| 2 | 트레이너 엔드게임 모드 | ✅ 사이트 반영 (테이블베이스 채점, 최선·까다로운 상대, 반복) | `site/js/endgame.js` |
| 3 | 엔진 풀 스파링 도구 (로컬) | ✅ Maia-3 풀 + 판정 + p, 순환, 자동 강도, 끝난 뒤 결과가 바뀐 수 | `scripts/sparring.py`, `tools/sparring/` |
| 4 | 엔진 검증·보정 | ✅ 사람다움 검증(1-2a) / ⏳ 강도 표(R·p별) | `scripts/human_eval.py` |
| 5 | 기술 모듈 포지션 세트 G·D | ⏳ 교재·내 게임 필요 | — |
| 6 | 내 게임 분석 | ⏳ 계정 이름 필요 | — |
| 7 | (선택) 브라우저 스파링 | ⏳ 로컬 스파링을 써 본 뒤 | — |

## 7. 정할 것
- [ ] **교재**: 이미 가진 책, 살 책. 필수 추천은 Silman(또는 Chessable판), 『Grind Like a Grandmaster』, 『The Complete Chess Swindler』. 그다음 de la Villa, Shereshevsky
- [ ] **시간 예산**: 주 몇 회, 회당 몇 분
- [ ] **엔진 풀 시작 구성**: 테이블베이스 + Maia-3 + Stockfish(대조군)로 시작할지
- [ ] **내 게임 분석 계정 이름**
- [ ] 1단계를 언제 시작할지 (오프닝 연습과 병행할지)

---

## 출처
- Silman 목차: [Library of Congress](https://catdir.loc.gov/catdir/toc/ecip076/2006037884.html), [Chessable판](https://www.chessable.com/mt1/silmans-complete-endgame-course-from-beginner-to-master/course/199399/)
- de la Villa 목차: [Google Books](https://books.google.com/books/about/100_Endgames_You_Must_Know.html?id=JSJBCwAAQBAJ), [NIC 샘플](https://www.newinchess.com/media/wysiwyg/product_pdf/9026H.pdf)
- 『Grind Like a Grandmaster』 목차: [Perlego](https://www.perlego.com/book/5299371/grind-like-a-grandmaster-how-to-keep-pressing-until-your-opponent-cracks-pdf), [NIC 샘플](https://www.newinchess.com/media/wysiwyg/product_pdf/9177.pdf)
- 『The Complete Chess Swindler』 구성: [Barnes & Noble](https://www.barnesandnoble.com/w/the-complete-chess-swindler-david-smerdon/1136295643), [Forward Chess 서평](https://forwardchess.com/blog/review-the-complete-chess-swindler/), [British Chess News](http://britishchessnews.com/2020/09/23/the-complete-chess-swindler/)
- Shereshevsky 『Endgame Strategy』 장 구성: [Barnes & Noble](https://www.barnesandnoble.com/w/endgame-strategy-m-i-shereshevsky/1102586469), [Chessentials 서평](https://chessentials.com/endgame-strategy-book-review/)
- 엔진: [Maia-3](https://lichess.org/@/ashtonanderson/blog/introducing-maia-3-free-and-open-source/vCPPRtX3), [CSSLab/maia3](https://github.com/CSSLab/maia3), [CSSLab/maia-chess](https://github.com/CSSLab/maia-chess), [Maia-2 논문](https://arxiv.org/abs/2409.20553), [Stockfish UCI 문서](https://github.com/official-stockfish/Stockfish/wiki/UCI-&-Commands), [약화 엔진 포럼 의견](https://talkchess.com/viewtopic.php?p=974945)
