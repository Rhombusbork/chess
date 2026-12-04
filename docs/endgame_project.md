# 엔드게임 프로젝트

> 구조: A / B / C에서 이어지는 엔드게임 + 이론 엔드게임
> 상태: **계획 단계 (2026-12-04)**. 오프닝 아이디어를 익힌 뒤 시작한다.
> **방향 (2026-12-04 결정)**: 구조 특화보다 **기본 이론을 트레이너로 최대한 철저히** 먼저 익힌다. 목표는 "이길 엔드게임을 이기고, 질 엔드게임을 비기는" 쥐어짜내기 능력이다.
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

### 1-5. "쥐어짜내기" 능력 (2026-12-04 추가 조사)
이길 엔드게임을 끝까지 이기는 능력(그라인드)과, 질 엔드게임을 비기는 능력(수비)에 대한 자료다.

**그라인드 (이기는 쪽)**
- 칼센의 엔드게임은 비법 하나가 아니다. 기물 조화, 정확한 평가, 킹 활동, 인내, 신중한 폰 운용, **새 약점을 만드는 능력**이 합쳐진 것이다. 대응 칸 기동(triangulation)과 여유 템포가 자주 결정적이다. ([7 Lessons from Carlsen's Endgame Play](https://thechessworld.com/articles/endgame/7-things-we-can-learn-from-magnus-carlsens-endgame-play/), [Play Equal Endgame like Carlsen](https://www.chess.com/blog/SmarterChess/play-equal-endgame-like-magnus-carlsen-4-essential-rules-to-master))
- 칼센도 동등한 엔드게임에서 58%(다른 2800대는 54%) 정도다. **기적 같은 역전이 아니라 작은 우위를 꾸준히 쌓는 것**이다. ([How well does Carlsen score in equal endgames](https://www.lichess.org/@/jk_182/blog/how-well-does-carlsen-score-in-equal-endgames/LTmTBISh))
- 그라인드 명국을 주석과 함께 본다. ([Grind Like Magnus Carlsen (Chess.com 레슨)](https://www.chess.com/is/lessons/grind-like-magnus-carlsen), [Squeezing water from a stone](https://lichess.org/@/VoicelessFeather/blog/squeezing-water-from-a-stone/T9tLhjCA))

**수비 (지는 쪽)**
- GM Jan Markos의 네 가지 수비법: **요새 쌓기, 반격, 버틸 수 있는 엔드게임으로 단순화, 상대 계획 방해.** 수비 능력을 프로에게 가장 중요한 기술로 꼽는다. ([The Winning Academy 11](https://en.chessbase.com/post/the-winning-academy-11-the-most-important-skill-of-a-chess-professional))
- 수비 도구 상자는 **이론 엔드게임 지식**이다. 비기는 패턴(필리도르, 잘못된 비숍, 폰 없는 엔드게임의 다수가 무승부)을 알아야 어디로 단순화할지 안다. ([Ultimate guide to defending lost positions](https://lichess.org/@/datajunkie/blog/10-the-ultimate-guide-to-defending-lost-positions-in-chess/dqqChSgS), [6 strategies to save bad positions](https://www.chess.com/blog/attilaturzo/6-strategies-to-save-bad-positions))
- 마음가짐: 서둘러 포기하지 않기, 유일한 수 찾기, 감정으로 두지 않기. 기술적으로는 이기지만 **지루하고 긴 엔드게임을 상대에게 주면** 상대가 실수하기 쉽다.

**연습 방법: 직접 둬 보기(play-out)**
- Dvoretsky 교재도 연습 포지션을 코치나 친구와 직접 둬 보라고 권한다. **먼저 두고 나중에 분석하면** 아이디어와 실전적 해법이 더 오래 남는다. ([Endgame novelty (Chess.com)](https://www.chess.com/article/view/endgame-novelty), [The Dvoretsky training technique](https://lichess.org/@/feynarun/blog/the-dvoretsky-training-technique/TAkGki7Q), [Playing out positions on Playchess](https://en.chessbase.com/post/playing-out-positions-on-playchess))
- 연습 상대가 중요하다. Stockfish는 진 포지션에서 사람처럼 버티지 않는다. **테이블베이스(7기물 이하)는 완벽하게 수비한다.** 7기물 이상은 사람(친구, 코치)이 가장 좋다. (1-3 참고)
- 실전형 연습서: Glenn Flear 『Practical Endgame Play – Beyond the Basics』(양쪽 기물 2개 대 2개, 2개 대 1개 엔드게임), Jacob Aagaard 『Grandmaster Preparation: Endgame Play』(실전 예제 풀이, 고급). ([Flear](https://www.nobleknight.com/P/2148324423/Practical-Endgame-Play---Beyond-the-Basics), [Aagaard](https://newinchess.com/gm-preparation-endgame-play))

---

## 2. 공부법: 이론 먼저, 철저하게

### 2-1. 순서
| 단계 | 내용 | 도구 |
|---|---|---|
| **1. 이론 엔드게임 (메인)** | 7기물 이하 기본 이론을 **최대한 철저히**. 이기는 방법과 비기는 방법을 양쪽 색으로 | 트레이너 엔드게임 모드(테이블베이스), Silman 책 |
| 2. 쥐어짜내기 연습 | 이론 포지션을 "까다로운 상대"와 둬서 실전 감각으로 만든다 | 트레이너(까다로운 수비·공격 모드), 친구와 play-out |
| 3. 구조 엔드게임 (나중) | 내 레퍼토리 A/B/C에서 이어지는 엔드게임 | 사람과 play-out, Stockfish 분석 |

**왜 이론이 먼저인가**: 이론은 **수비의 도구 상자**이기도 하다. 질 엔드게임을 비기려면 "어디로 단순화하면 비기는지"(필리도르, 잘못된 비숍, 다른 색 비숍 등)를 알아야 한다. 이길 엔드게임을 이기려면 "어떤 포지션이 이기는 포지션인지"(루세나, 핵심 칸)를 알아야 목표가 생긴다.

### 2-2. 이론 커리큘럼 (안)
모두 7기물 이하라 테이블베이스로 정답 확인이 된다. 각 항목은 **"이기는 쪽 방법 / 비기는 쪽 방법"을 한 문장으로** 정리하고, 양쪽 색으로 연습한다.

| 분야 | 주제 |
|---|---|
| 기본 메이트 | K+Q 대 K, K+R 대 K, K+2B 대 K (K+B+N은 선택) |
| 킹+폰 | 핵심 칸, 대립, 정사각형 규칙, 룩 폰의 예외 |
| 폰 엔드게임 | 바깥 통과폰, 보호 통과폰, 브레이크스루, 삼각 기동(대응 칸 기초), 2폰 대 1폰 |
| 룩 엔드게임 | **루세나**(다리 놓기), **필리도르**(3랭크 수비), 뒷랭크 수비, 짧은 쪽·긴 쪽 수비, 룩은 통과폰 뒤에, 룩 대 폰(킹 차단) |
| 퀸 엔드게임 | 퀸 대 7랭크 폰(이기는 폰과 비기는 a·c·f·h 폰), 퀸 대 룩(고급, 선택) |
| 마이너 피스 | 잘못된 비숍 + 룩 폰, 비숍 대 폰, 나이트 대 폰, 같은 색 비숍 막기, **다른 색 비숍 무승부**, 룩 대 비숍·룩 대 나이트(비기는 구석과 자리) |

- 순서는 Silman 책의 레이팅 구간을 따라 쉬운 것부터 간다.
- ⚠️ 이 구간은 암기 구간이다. 대신 수순이 아니라 **방법**(예: 루세나는 "룩으로 다리를 놓는다")을 외운다.

### 2-3. 쥐어짜내기 연습 (이론 위에 얹는다)
엔진 분석만으로는 안 된다. **저항하는 상대**를 상대로 직접 두는 경험이 필요하다. 그래서 세 가지를 조합한다.

1. **까다로운 상대와 직접 두기 (트레이너)**
   - **이기는 연습**: 테이블베이스 상대가 그냥 최선 수비가 아니라 **내가 실수하기 가장 쉬운 수비**를 고른다(아래 3장 명세). 이기는 수가 하나뿐인 포지션을 계속 만나게 된다.
   - **비기는 연습**: 내가 비기는 쪽이고, 상대가 **내가 비기는 수가 가장 적은 포지션**으로 몰아간다. 유일한 수를 찾는 연습이다.
   - 결과가 바뀐 수(승 → 무, 무 → 패)를 기록하고, 그 포지션을 반복 목록에 넣는다.
2. **사람과 둬 보기 (7기물 이상, 구조 엔드게임)**
   - 친구나 Lichess에서 포지션을 정해 도전하고 색을 바꿔 다시 둔다. **먼저 두고 나중에 분석한다**(Dvoretsky 방식).
   - 엔진(Stockfish)은 분석용으로만 쓴다. 연습 상대로는 쓰지 않는다.
3. **내 실전에서 끝까지 두기**
   - 온라인 래피드에서 비기거나 진 엔드게임도 끝까지 둔다. 수비 경험은 실전에서만 쌓인다.
   - 결과가 바뀐 엔드게임은 `reviews/`에 기록한다. "어느 수에서 결과가 바뀌었나"를 테이블베이스나 엔진으로 찾는다.

**명국 읽기 (보조)**: 그라인드(칼센 등)와 수비(요새) 명국을 주석과 함께 본다. 원칙은 **새 약점 만들기, 서두르지 않기, 킹 활동, 좋은 기물 남기기**(그라인드)와 **요새, 반격, 단순화, 방해**(수비)다.

### 2-4. 구조 엔드게임 (3단계, 나중에)
오프닝 레퍼토리에서 이어지는 엔드게임이다. 이론과 쥐어짜내기 연습이 어느 정도 된 뒤에 한다.

| 구조 | 자주 나오는 엔드게임 | 핵심 질문 |
|---|---|---|
| B 프렌치 | 흑의 나쁜 흰칸 비숍 대 백 나이트·좋은 비숍 | 흑은 비숍을 언제 체인 밖으로 꺼내거나 교환하나? 백은 어떻게 약점을 두 개로 만드나? |
| A KIA | 백 e5 폰이 남은 엔드게임, 흑의 퀸사이드 다수 폰 | e5가 강점인가 약점인가? |
| C KID | 백의 퀸사이드 공간 대 흑의 다크 칸 비숍 | g7 비숍이 e5 뒤에 막혔나? |
| 익스체인지 (프렌치 1장, KID 1-6, KIA 4-2) | 퀸 없는 대칭 중앙 | 킹 중앙화, 열린 파일, 구멍 칸 |

---

## 3. 트레이너 엔드게임 모드 명세 (트레이너 세션용)

> 트레이너 제작 세션이 이 절을 보고 구현한다. 데이터 형식과 UI는 그 세션에서 정한다.

### 3-1. 데이터
- 포지션 목록: `endgames/*.pgn` 또는 JSON. 항목마다 **FEN, 내 색, 목표(승/무), 주제, 한 줄 방법 설명**(예: "루세나: 룩을 4랭크로 올려 다리를 놓는다").
- 빌드 단계에서 테이블베이스로 목표가 맞는지(그 포지션이 정말 승/무인지) 확인한다.

### 3-2. 테이블베이스
- **Lichess 테이블베이스 API**: `https://tablebase.lichess.ovh/standard?fen=...` (토큰 불필요, 브라우저 호출 가능: CORS 허용 확인함). 7기물 이하.
- 응답: 포지션 결과(`category`: win / draw / loss 등)와 수마다 결과, `dtz`, `dtm`.
- 응답은 브라우저에 캐시한다(요청 수를 줄인다).

### 3-3. 채점
- 내 수가 **목표 결과를 유지하면 정답**이다. 이기는 포지션에서 이기는 수, 비기는 포지션에서 비기는 수.
- 결과가 떨어지면(승 → 무, 무 → 패) 그 자리에서 알려주고 되돌린다. 정답 수 목록과 한 줄 설명을 보여준다.
- 이기는 쪽이 너무 오래 걸리면(예: DTZ가 계속 늘어나면) "진전이 없다"고 경고한다. 50수 규칙을 감안한다.

### 3-4. 상대 수 선택 (모드 3가지)
| 모드 | 상대가 고르는 수 | 목적 |
|---|---|---|
| 최선 | 지는 쪽은 DTM(또는 DTZ)이 가장 긴 수, 비기는 쪽은 비기는 수 | 기본 연습 |
| **까다로운 수비** | 지는 쪽의 수 중에서, **그 수 다음에 내가 둘 수 있는 이기는 수가 가장 적은 수.** 동률이면 DTM이 긴 수 | 이기는 쪽 그라인드 연습 |
| **까다로운 공격** | 이기려는 쪽(무승부 포지션)의 수 중에서, **그 수 다음에 내가 둘 수 있는 비기는 수가 가장 적은 수** | 비기는 쪽 수비 연습 |

- 까다로운 모드는 후보 수마다 다음 포지션을 한 번 더 조회해야 한다. 요청 수가 늘어나므로 캐시가 중요하다.

### 3-5. 반복
- 포지션 단위 간격 반복. 실패한 포지션과 **결과가 바뀐 지점의 포지션**을 따로 저장해서 다시 낸다.
- 같은 포지션을 **색을 바꿔** 연습할 수 있게 한다(이기는 쪽과 비기는 쪽).

---

## 4. 정할 것
- [ ] 시작 시점: 오프닝 라인을 트레이너에서 어느 정도 익히면 넘어갈지
- [ ] 이론 교재: Silman(레이팅 구간별) / Chessable 100 Endgames / 둘 다
- [x] 트레이너에 엔드게임 모드 추가 → 3장 명세 (2026-12-04)
- [ ] 포지션 노트 폴더 이름 (`endgames/` 제안)
- [ ] 사람 연습 상대(친구, 코치) 구하기
