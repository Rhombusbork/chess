# 엔드게임 프로젝트

> 구조: A / B / C에서 이어지는 엔드게임 + 이론 엔드게임
> 상태: **계획 단계 (2026-12-04)**. 오프닝 아이디어를 익힌 뒤 시작한다.
> 공통 원칙과 저장소 안내는 `CLAUDE.md`를 본다.

---

## 1. 웹에서 모은 의견 (2026-12-04 조사)

출처는 대부분 Chess.com·Lichess 블로그와 포럼, 코치 글이다. 정식 연구가 아니라 **커뮤니티와 코치의 의견**으로 읽는다.

### 1-1. 대부분이 동의하는 것
- **엔드게임 공부는 두 갈래로 나뉜다.**
  - **이론 엔드게임**: 기물이 적고 정답 방법이 정해진 포지션. K+P 대 K, 루세나, 필리도르 같은 것. "기본 블록"이라 부른다.
  - **실전(전략) 엔드게임**: 내 게임에서 나오는, 정해진 해법이 없는 포지션. 킹 활동, 약점, 폰 구조 같은 원칙으로 둔다.
  - 둘 다 필요하다는 데는 대체로 동의한다. 어느 쪽이 더 중요한지는 의견이 갈린다. ([The 2 Types of Endgames](https://www.chess.com/blog/EnergeticHay/the-2-types-of-endgames), [What's the point of studying the endgame](https://zwischenzug.substack.com/p/whats-the-point-of-studying-the-endgame))
- **기본 개념부터, 쉬운 것에서 어려운 것으로.** 대립(opposition), 정사각형 규칙, 핵심 칸, 브레이크스루를 먼저 익힌다. 어떤 엔드게임이 이기고 비기는지 알면 실전에서 계산을 줄일 수 있다. ([ChessMood, GM Hovhannisyan](https://chessmood.com/blog/the-importance-of-learning-chess-endgames-and-how-to-do-it-effectively), [Decisive Vision](https://www.chess.com/blog/AjedrezdeSilicio/decisive-vision-the-power-of-mastering-theoretical-endgames))
- **명국을 본다.** 엔드게임을 잘 두는 선수의 게임에서 기술을 배운다. ([How do I master endgames effectively?](https://www.chess.com/blog/TVLAVIN/how-do-i-master-endgames-effectively))
- **내 엔드게임을 복기한다.** 이길 수 있었는데 못 이긴 곳, 비길 수 있었는데 진 곳을 찾는다. 엔진을 켜기 전에 먼저 스스로 실수를 찾는다. ([Chess.com 포럼](https://www.chess.com/forum/view/endgames/how-should-beginners-study-endgames))
- **카파블랑카의 조언**: 엔드게임을 다른 모든 것보다 먼저 공부하라. 엔드게임 실력은 따로 키울 수 있고, 다른 단계의 기초가 된다. ([Decisive Vision](https://lichess.org/@/AjedrezdeSilicio/blog/decisive-vision-the-power-of-mastering-theoretical-endgames/WxFMKBRu))

### 1-2. 책과 코스 순서
포럼에서 가장 흔한 추천은 **한 권이 아니라 순서**다. ([Lichess 서평: Silman vs 100 Endgames](https://lichess.org/@/RJblue/blog/book-review-silmans-endgame-course-vs-100-endgames/mEi0EhzR), [Chess.com 포럼](https://www.chess.com/forum/view/chess-equipment/endgame-book-silman-or-dvoretsky))

| 순서 | 책 | 대상 | 특징 |
|---|---|---|---|
| 1 | Jeremy Silman, 『Silman's Complete Endgame Course』 | 입문~2300 | **레이팅 구간별로 장이 나뉜다.** 내 레이팅 구간까지만 읽으면 된다. 1800 이하에게 가장 많이 추천된다 |
| 2 | Jesús de la Villa, 『100 Endgames You Must Know』 | 클럽~IM | 꼭 알아야 할 엔드게임을 유형별로 정리했다. Silman과 Dvoretsky 사이의 다리 역할. **Chessable 코스로 있다**(MoveTrainer 반복 학습) |
| 3 | Mark Dvoretsky, 『Dvoretsky's Endgame Manual』 | 마스터 이상 | 가장 어려운 책. 지금은 필요 없다 |

- de la Villa 책은 클럽 선수에게 맞다는 평과, 2000 이상에게 맞다는 평이 함께 있다. ([Chess.com: 100 Endgames](https://www.chess.com/blog/ForwardChess/100-endgames-vital-lessons-for-every-chess-player), [Finding the Best Endgame Courses on Chessable](https://www.chess.com/article/view/the-best-endgame-courses-on-chessable))
- 전략 엔드게임: Mikhail Shereshevsky, 『Endgame Strategy』. 킹 중앙화, **두 약점의 원칙**, 나이트 대 비숍 싸움을 원형적인 예제로 설명한다. ([Chess.com 소개](https://www.chess.com/article/view/quotendgame-strategyquot-by-mikhail-shereshevsky))

### 1-3. 엔진·테이블베이스로 연습할 때
- **"포지션을 직접 둬 보기"(play-out)**를 많이 추천한다. 포지션을 정해 엔진이나 친구와 두고, 색을 바꿔 다시 둔다. ([Lichess 블로그](https://lichess.org/@/CheckRaiseMate/blog/whats-the-point-of-studying-the-endgame/rg2K4JV5))
- **주의: Stockfish는 진 포지션에서 수비를 잘 안 한다.** 루세나에서 룩을 그냥 내주는 식이라 이기는 기술 연습 상대로는 약하다. **기물 7개 이하는 테이블베이스**(완벽한 수비)를 상대로 연습하는 편이 낫다는 의견이 있다. ([Lichess 포럼](https://lichess.org/forum/general-chess-discussion/looking-for-a-bot-to-practice-endgames), [Engine sparring](https://64squares.substack.com/p/engine-sparring))
- Lichess의 Practice 메뉴에 엔드게임 연습이 있고, Chesstempo에도 엔드게임 훈련이 있다. ([Lichess 공지](https://en.lichess.org/blog/WKhcaCUAAIVBvnv5/announcing-practice))
- 사람 상대 연습의 장점: 코치나 친구는 **왜 그런지 말로 설명**해 준다.

### 1-4. 폰 구조와 비숍
- **카파블랑카 규칙**: 내 폰은 내 비숍과 **반대 색** 칸에 둔다. 그러면 비숍이 좋은 비숍이 된다. ([Master Preparation 강의](https://www.csee.umbc.edu/~sherman/Chess/masterprep/lectures/fall96/less10.html))
- **나쁜 비숍이 곧 지는 것은 아니다.** 요새(fortress)로 버틸 수 있다. 공격하는 쪽은 **약점 사이의 거리를 벌려** 수비를 어렵게 만든다. ([My Investigations #4](https://www.chess.com/blog/vinniethepooh/my-investigations-4-same-colour-bishop-endgame-the-bad-bishop), [the bishop show](https://www.chess.com/article/view/the-bishows-show-bad-bishop))
- 프렌치나 KID 구조에 특화된 엔드게임 자료는 이번 조사에서 찾지 못했다. Shereshevsky·Slutsky의 『Mastering the Endgame』이 닫힌 포지션 엔드게임을 다룬다는 말이 있지만 **목차를 확인하지 못했다.** `[확인 필요]`

---

## 2. 내 방식으로 정리한 공부법

오프닝 프로젝트의 원칙(아이디어 > 암기, 적은 구조, 양쪽 색 경험)을 엔드게임에도 그대로 쓴다.

### 2-1. 두 트랙

| 트랙 | 무엇 | 비중 | 원칙 |
|---|---|---|---|
| **T1. 이론 엔드게임** | 정해진 방법이 있는 포지션 | 약 40% | **⚠️ 암기 구간.** 최소한의 목록만 정확히 외운다. 트레이너로 반복한다 |
| **T2. 구조 엔드게임** | 내 레퍼토리 구조(A/B/C)에서 이어지는 엔드게임 | 약 60% | 아이디어 중심. "이 엔드게임에서 누가 좋고, 계획은 무엇인가"를 한 문장으로 말할 수 있게 한다 |

### 2-2. T1: 이론 엔드게임 최소 목록 (안)
Silman 책의 내 레이팅 구간과 겹치는 것부터 시작한다. 각 항목은 **"이기는 방법 / 비기는 방법"을 한 문장으로** 정리한다.

1. **킹+폰 대 킹**: 대립, 핵심 칸, 정사각형 규칙
2. **폰 엔드게임 기본**: 바깥 통과폰, 브레이크스루, 삼각 기동
3. **룩 엔드게임 3대 포지션**: 루세나(이기기), 필리도르(비기기), 룩을 폰 뒤에 두기
4. **퀸 대 7랭크 폰**: 이기는 폰과 비기는 폰(a·c파일)
5. **잘못된 비숍 + 룩 폰**: 비기는 대표 패턴
6. **다른 색 비숍**: 폰이 많아도 비기는 경우가 많다

### 2-3. T2: 구조 엔드게임 (내 레퍼토리와 연결)
오프닝에서 중반을 거쳐 기물이 교환되면 자주 나오는 엔드게임이다.

| 구조 | 자주 나오는 엔드게임 | 핵심 질문 |
|---|---|---|
| B 프렌치 | **흑의 나쁜 흰칸 비숍** 대 백 나이트 또는 좋은 비숍 | 흑은 비숍을 언제 체인 밖으로 꺼내거나 교환하나? 백은 어떻게 약점을 두 개로 만드나? |
| A KIA | 백 e5 폰이 남은 엔드게임, 흑의 퀸사이드 다수 폰 | e5가 강점인가 약점인가? 흑의 퀸사이드 통과폰이 빠른가? |
| C KID | 백의 퀸사이드 공간 대 흑의 다크 칸 비숍 | g7 비숍이 e5 폰 뒤에 막혔나? …Bf8–c5로 살릴 수 있나? |
| 익스체인지 (프렌치 1장, KID 1-6, KIA 4-2) | **퀸 없는 대칭 중앙** | 킹 중앙화, 열린 파일, 구멍 칸(d5·d6) 차지 |

- 공통 원칙(Shereshevsky): **킹 활동, 두 번째 약점 만들기, 서두르지 않기, 좋은 기물은 남기고 나쁜 기물은 교환하기.**
- **양쪽 색 경험**: 같은 엔드게임을 좋은 쪽과 나쁜 쪽으로 번갈아 둔다. 예를 들어 나쁜 흰칸 비숍 엔드게임은 프렌치(흑)에서 내가 수비하는 쪽이고, KIA(백)에서는 공격하는 쪽이다.

### 2-4. 학습 사이클 (주제 하나당)
1. **개념**: 주제의 원칙을 3~5줄로 요약한다. (`endgames/` 노트)
2. **기준 포지션**: T1은 책의 포지션을, T2는 내 레퍼토리에서 나오는 포지션을 고른다.
3. **명국**: 그 주제가 나온 명국 2~3판. 대국자 정보는 확실한 것만 쓴다.
4. **둬 보기**: 포지션을 양쪽 색으로 둔다.
   - 기물 7개 이하: 테이블베이스와 비교해서 정답을 확인한다.
   - 그 이상: 사람 또는 엔진과 둔다. 엔진이 진 쪽을 잘 수비하지 않는다는 점을 감안한다.
5. **반복**: T1 포지션은 트레이너에 넣어 간격 반복한다.
6. **복기**: 실전에 나온 엔드게임은 `reviews/`에 기록한다.

### 2-5. 도구
- **Chessable**: 『100 Endgames You Must Know』 코스를 T1 반복 학습에 쓴다. 사 둔 코스가 있으면 그걸 우선한다.
- **자체 트레이너 확장 (제안)**: 지금은 오프닝 라인만 연습한다. 엔드게임 포지션(FEN)에서 시작해 정답 수를 두는 모드를 추가할 수 있다. 정답은 Lichess 테이블베이스(7기물 이하)나 Stockfish로 검증한다.
- **Lichess Practice**: 기본 엔드게임 연습 메뉴.
- **Stockfish(로컬)**: 7기물 이상 전략 엔드게임에서 평가 확인.

---

## 3. 정할 것
- [ ] 시작 시점: 오프닝 라인을 트레이너에서 어느 정도 익히면 넘어갈지
- [ ] T1 교재: Silman(레이팅 구간별) / Chessable 100 Endgames / 둘 다
- [ ] 트레이너에 엔드게임 모드를 추가할지
- [ ] 노트 폴더 이름 (`endgames/` 제안)
