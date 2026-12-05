// 엔드게임 모드 (docs/endgame_project.md 3장): 테이블베이스로 채점하고, 테이블베이스 상대와 둔다.
import { Chess } from '../vendor/chess.js';
import { Chessground } from '../vendor/chessground.min.js';
import { store, save, setCursor, fromCursor } from './storage.js';
import { INTERVALS, MAX_STAGE, STAGE_LABELS, recording, relTime } from './srs.js';

const COLOR = { w: 'white', b: 'black' };
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const GOAL_TEXT = { win: '이기기', draw: '비기기' };
const PIECE_KO = { p: '폰', n: '나이트', b: '비숍', r: '룩', q: '퀸', k: '킹' };
const REF_MAX = 40; // 틀린 수 뒤 반박 수순을 보여 주는 최대 길이 (반수)

// ── 테이블베이스 (Lichess API, 7기물 이하) ──
const tbCache = new Map();
let tbQueue = Promise.resolve();
export function tablebase(fen) {
  const key = fen.split(' ').slice(0, 4).join(' ');
  if (tbCache.has(key)) return tbCache.get(key);
  // 요청을 한 줄로 세워서 API에 부담을 주지 않는다
  const p = (tbQueue = tbQueue.then(async () => {
    for (let i = 0; i < 4; i++) {
      const r = await fetch('https://tablebase.lichess.ovh/standard?fen=' + encodeURIComponent(fen));
      if (r.status === 429) { await new Promise((ok) => setTimeout(ok, 3000 * (i + 1))); continue; }
      if (!r.ok) throw new Error('테이블베이스 ' + r.status);
      return r.json();
    }
    throw new Error('테이블베이스 요청이 너무 많습니다. 잠시 후 다시 하세요.');
  }));
  tbCache.set(key, p);
  p.catch(() => tbCache.delete(key));
  return p;
}

/** 수를 둔 쪽 시점의 결과: 2 = 승, 1 = 무, 0 = 패 (cursed·blessed는 실전상 무승부) */
const afterMove = (cat) => ({ loss: 2, 'maybe-loss': 2, win: 0, 'maybe-win': 0 }[cat] ?? 1);
/** 차례인 쪽 시점의 결과 */
const atTurn = (cat) => ({ win: 2, 'maybe-win': 2, loss: 0, 'maybe-loss': 0 }[cat] ?? 1);
const GOAL_LEVEL = { win: 2, draw: 1 };
const dist = (m) => Math.abs(m.dtm ?? m.dtz ?? 0);
/** 반복 판정용 포지션 키 (기물·차례·캐슬링·앙파상) */
const posKey = (fen) => fen.split(' ').slice(0, 4).join(' ');

// ── 상대의 기억: 포지션마다 예전에 둔 수 (다음 판에는 안 둔 수를 먼저 시도) ──
// 이 브라우저에만 저장되는 편의 기능이라 복습 기록(store)과 따로 둔다.
const MEM_KEY = 'chess-eg-oppmem-v1';
let oppMem = null;
function memLoad() {
  if (oppMem) return oppMem;
  try { oppMem = JSON.parse(localStorage.getItem(MEM_KEY) || '{}') || {}; } catch { oppMem = {}; }
  return oppMem;
}
const memHas = (id, key, uci) => !!memLoad()[id]?.[key]?.includes(uci);
function memAdd(id, key, uci) {
  const m = memLoad();
  const pos = (m[id] ||= {});
  const list = (pos[key] ||= []);
  if (!list.includes(uci)) list.push(uci);
  const keys = Object.keys(pos);
  if (keys.length > 300) delete pos[keys[0]]; // 포지션당 기억 크기 제한
  try { localStorage.setItem(MEM_KEY, JSON.stringify(m)); } catch { /* 저장 못 해도 연습은 된다 */ }
}

// ── 상대 작전: 판마다 하나를 골라 이기려는 방식을 바꾼다 ──
const STYLES = [
  { name: '폰 돌진', push: 90, kingNear: 6, raid: 0, trap: 1, sac: false },
  { name: '킹 침투', push: 15, kingNear: 4, raid: 25, trap: 1, sac: false },
  { name: '함정 파기', push: 30, kingNear: 10, raid: 5, trap: 2.5, sac: false },
  { name: '희생 시도', push: 40, kingNear: 8, raid: 10, trap: 1.5, sac: true },
];

// ── 포지션 단위 간격 반복 (store.endgames) ──
const egRec = (id) => store.endgames[id];
const isDue = (id, now = Date.now()) => !!egRec(id) && egRec(id).due <= now;
function grade(id, perfect) {
  if (!recording()) return null;
  const now = Date.now();
  const r = store.endgames[id] || { stage: 0, reviews: 0, lapses: 0, introduced: now };
  r.reviews++;
  r.last = now;
  if (perfect) r.stage = Math.min(r.stage + 1, MAX_STAGE);
  else { r.stage = 1; r.lapses++; }
  r.due = now + INTERVALS[r.stage - 1];
  store.endgames[id] = r;
  save();
  return r;
}
function stageText(id) {
  const r = egRec(id);
  if (!r) return '<span class="muted">새 포지션</span>';
  return `${r.stage}단계 · ${isDue(id) ? '<b class="due">복습 필요</b>' : relTime(r.due)}`;
}

// ── 테마 = 지식 레슨: 모든 포지션은 먼저 읽을 이론(레슨)에 연결된다 ──
const lessonRead = (id) => !!store.lessons?.[id]?.read;
/** 레슨 순서대로 [{ lesson, pids }], 레슨이 없는 포지션은 모듈별로 뒤에 붙인다 */
export function themesOf(DATA, LS) {
  const out = [], used = new Set();
  for (const l of LS?.lessons || []) {
    const pids = Object.keys(DATA.positions).filter((pid) => DATA.positions[pid].lessons?.[0] === l.id);
    // 레슨 자체 연습(책 포지션)을 먼저, 실전·내 대국을 뒤에
    pids.sort((a, b) => (DATA.positions[a].module === l.id ? 0 : 1) - (DATA.positions[b].module === l.id ? 0 : 1));
    pids.forEach((x) => used.add(x));
    if (pids.length) out.push({ lesson: l, pids });
  }
  for (const m of DATA.modules) {
    const pids = m.positions.filter((x) => !used.has(x));
    if (pids.length) out.push({ lesson: null, module: m, pids });
  }
  return out;
}
/** 이 포지션을 두기 전에 읽을 레슨 중 아직 안 읽은 것 */
const unreadLesson = (p, LS) => (p.lessons || []).map((id) => LS?.lessons.find((l) => l.id === id)).find((l) => l && !lessonRead(l.id));

/** 다음에 새로 둘 엔드게임 포지션들 (테마 순서, 마지막으로 둔 포지션 바로 다음부터) */
export function freshEndgames(DATA, LS) {
  return fromCursor(themesOf(DATA, LS).flatMap((t) => t.pids), 'endgame', (id) => !egRec(id));
}

// ── 목록 화면 ──
export function renderEndgameHome(app, DATA, start, LS) {
  const themes = themesOf(DATA, LS);
  const ids = themes.flatMap((t) => t.pids);
  const due = ids.filter((id) => isDue(id));
  const fresh = fromCursor(ids, 'endgame', (id) => !egRec(id)); // 마지막으로 둔 포지션 바로 다음부터
  const s = store.settings;
  app.innerHTML = `
    ${recording() ? '' : '<p class="banner">기록 안 함 모드입니다. 결과가 복습 일정에 저장되지 않습니다.</p>'}
    <h2>엔드게임</h2>
    <p class="muted small">테이블베이스(7기물 이하 정답표)가 채점하고 상대를 둡니다. 목표(이기기·비기기)를 지키지 못하는 수를 두면 되돌립니다. 인터넷 연결이 필요합니다.</p>
    <section class="cards">
      <div class="card big"><div class="num">${due.length}</div><div>복습할 포지션</div>
        <button class="btn primary" data-a="due" ${due.length ? '' : 'disabled'}>복습 시작</button></div>
      <div class="card big"><div class="num">${fresh.length}</div><div>새 포지션</div>
        <button class="btn" data-a="fresh" ${fresh.length ? '' : 'disabled'}>새 포지션 연습</button>
        ${fresh.length ? `<p class="small">다음: <b>${esc(DATA.positions[fresh[0]].name)}</b></p>` : ''}</div>
    </section>
    <form class="form eg-opts">
      <label>상대 <select name="egOpp">
        <option value="best" ${s.egOpp === 'best' ? 'selected' : ''}>기본: 가장 오래 버팀 / 이기려고 둠</option>
        <option value="tricky" ${s.egOpp !== 'best' ? 'selected' : ''}>까다로운: 함정을 노리고, 반복을 피하며 끝까지 버팀</option>
      </select></label>
      <label>비기기 목표: 이만큼 버티면 성공 (내 수) <input type="number" name="egHold" min="5" max="100" value="${s.egHold}"></label>
    </form>
    <p class="small">테마마다 <b>이론(지식 레슨)을 먼저 읽고</b> 그 테마의 포지션을 둡니다. 책 포지션으로 원리를 확인한 뒤, 사람들이 실제로 틀린 실전 포지션에 적용합니다.
      이론을 읽지 않은 테마의 포지션을 열면 이론 화면이 먼저 나옵니다.</p>
    ${themes.map((t, k) => {
      const l = t.lesson, read = l && lessonRead(l.id);
      return `
      <details class="chapter" open>
        <summary><b>${l ? `${esc(l.id)} · ${esc(l.title)}` : `${esc(t.module.id)} ${esc(t.module.name)} <span class="muted small">(이론 연결 전)</span>`}</b>
          <span class="muted small">${t.pids.length}개</span>
          ${l ? (read ? '<span class="small muted">이론 읽음 ✓</span>' : '<span class="small due">이론 먼저</span>') : ''}
          ${l ? `<a class="btn small${read ? '' : ' primary'}" href="#/learn/${esc(l.id)}">이론 읽기</a>` : ''}
          <button class="btn small${l && !read ? '' : ' primary'}" data-a="theme" data-k="${k}">이 테마 연습</button></summary>
        ${l ? `<p class="small muted rule-line">${esc(l.rule)}</p>` : ''}
        <ul class="lines">${t.pids.map((id) => {
          const p = DATA.positions[id];
          return `<li><a href="#/endgame/${id}">${esc(p.name)}</a>
            <span class="badge ${p.goal === 'win' ? 's-A' : 's-C'}">${p.side === 'w' ? '백' : '흑'} · ${GOAL_TEXT[p.goal]}</span>
            <span class="small st">${stageText(id)}</span></li>`;
        }).join('')}</ul>
      </details>`;
    }).join('')}
    <p class="muted small foot">데이터 빌드: ${esc(DATA.generated)} · 포지션 ${ids.length}개</p>`;
  app.querySelector('.eg-opts').onchange = (e) => {
    const t = e.target;
    store.settings[t.name] = t.type === 'number' ? Math.max(5, +t.value || 20) : t.value;
    save();
  };
  app.onclick = (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.a === 'due') start(due);
    if (b.dataset.a === 'fresh') start(fresh);
    if (b.dataset.a === 'theme') start(themes[+b.dataset.k].pids);
  };
}

// ── 연습 화면 ──
export function renderEndgamePractice(app, DATA, ids, onExit, LS) {
  let i = 0;
  const results = [];
  ids = [...ids];
  const order = themesOf(DATA, LS).flatMap((t) => t.pids);
  app.onclick = null;
  app.innerHTML = `
    <div class="practice">
      <div class="board-col">
        <div class="session-bar"><b>엔드게임</b><span id="sess-n" class="muted small"></span>
          <a href="#/endgame" class="small">그만하기</a></div>
        <div id="gate" hidden></div>
        <div class="board-wrap"><div id="board" class="cg-wrap"></div></div>
        <div id="status" class="status"></div>
        <div id="controls" class="controls"></div>
      </div>
      <aside class="panel">
        <div class="line-head"><div id="line-name"></div><div id="badges"></div></div>
        <div id="theory" class="comment theory"></div>
        <div id="comment" class="comment"><div class="c-head">이 포지션에서</div><div class="c-body"></div></div>
        <div id="info" class="small muted"></div>
        <ol id="log" class="log"></ol>
        <div id="result"></div>
      </aside>
    </div>`;
  const $ = (id) => app.querySelector('#' + id);
  const t = new EndgameTrainer({ board: $('board'), status: $('status'), controls: $('controls'), log: $('log'), info: $('info') },
    { onFinish: finished });

  function load() {
    const id = ids[i], p = DATA.positions[id];
    $('sess-n').textContent = ids.length > 1 ? `${i + 1} / ${ids.length}` : '';
    $('line-name').textContent = p.name;
    $('badges').innerHTML = `<span class="badge ${p.goal === 'win' ? 's-A' : 's-C'}">${p.side === 'w' ? '백' : '흑'}으로 ${GOAL_TEXT[p.goal]}</span> <span class="small muted">${esc(p.topic)}</span>`;
    $('comment').querySelector('.c-body').textContent = p.method || '—';
    $('result').innerHTML = '';
    const ls = (p.lessons || []).map((x) => LS?.lessons.find((l) => l.id === x)).filter(Boolean);
    $('theory').innerHTML = ls.length ? `<div class="c-head">이론</div>${ls.map((l) => `
      <div><a href="#/learn/${esc(l.id)}"><b>${esc(l.id)} · ${esc(l.title)}</b></a><div class="small">${esc(l.rule)}</div></div>`).join('')}` : '';
    $('theory').hidden = !ls.length;
    const unread = unreadLesson(p, LS);
    if (unread) return gate(unread, () => t.load(id, p));
    t.load(id, p);
  }

  /** 이론 먼저: 안 읽은 레슨의 이론 부분(첫 예시 보드 전까지)을 보여 주고, 읽었다고 하면 연습을 시작한다 */
  function gate(l, go) {
    t.halt();
    let theory = '';
    for (const b of l.blocks) { if (b.type !== 'html') break; theory += b.html; }
    theory = theory.split(/<h3>예시/)[0]; // 예시 보드의 머리말은 레슨 전체에서 본다
    $('status').textContent = '';
    $('status').className = 'status';
    $('controls').innerHTML = '';
    const wrap = app.querySelector('.board-wrap');
    wrap.hidden = true;
    $('gate').hidden = false;
    $('gate').innerHTML = `
      <div class="gate">
        <div class="c-head">이론 먼저 · ${esc(l.id)}</div>
        <h3>${esc(l.title)}</h3>
        <div class="rule"><span class="c-head">한 줄 규칙</span><div>${esc(l.rule)}</div></div>
        <div class="lesson-text">${theory}</div>
        <p class="small muted">예시 보드(테이블베이스로 검증한 수순)는 레슨 전체에 있습니다.</p>
        <div class="row gap">
          <a class="btn" href="#/learn/${esc(l.id)}">레슨 전체 보기 (예시 보드)</a>
          <button class="btn primary" data-a="gate-ok">이론을 읽었습니다 → 연습 시작</button>
        </div>
      </div>`;
    $('gate').querySelector('[data-a="gate-ok"]').onclick = () => {
      store.lessons[l.id] = { ...(store.lessons[l.id] || {}), read: Date.now() };
      save();
      $('gate').hidden = true;
      $('gate').innerHTML = '';
      wrap.hidden = false;
      go();
    };
    window.scrollTo(0, 0);
  }

  function finished({ id, success, mistakes, myMoves, startDist, reason }) {
    const perfect = success && mistakes === 0;
    const r = grade(id, perfect);
    results.push(perfect);
    setCursor('endgame', id);
    const note = !recording() ? '기록 안 함 모드: 저장하지 않았습니다.'
      : perfect ? `${r.stage}단계로 올라감 · 다음 복습 ${relTime(r.due)}` : `1단계로 · 다음 복습 ${relTime(r.due)}`;
    const last = i >= ids.length - 1;
    const follow = last ? order[order.indexOf(id) + 1] : null; // 목록 순서상 바로 다음 포지션
    const res = $('result');
    res.innerHTML = `
      <div class="result ${perfect ? 'ok' : 'bad'}">
        <b>${success ? (mistakes ? `성공 (오답 ${mistakes}개)` : '완벽') : '실패'}</b> <span class="small">${esc(reason)}</span>
        <p class="small">내 수 ${myMoves}수${startDist ? ` · 시작 포지션의 테이블베이스 거리 ${startDist}` : ''}<br>${esc(note)}</p>
        <div class="row gap">
          <button class="btn" data-a="retry">다시</button>
          ${!last ? '<button class="btn primary" data-a="next">다음 포지션 →</button>'
            : follow ? `<button class="btn primary" data-a="follow">다음: ${esc(DATA.positions[follow].name)} →</button>`
            : '<button class="btn primary" data-a="done">끝내기</button>'}
        </div>
        ${last && results.length > 1 ? `<p class="small muted">세션: ${results.length}개 중 완벽 ${results.filter(Boolean).length}개</p>` : ''}
      </div>`;
    res.onclick = (e) => {
      const a = e.target.closest('button')?.dataset.a;
      if (a === 'next') { i++; load(); }
      if (a === 'follow') { ids.push(follow); i++; load(); }
      if (a === 'retry') load();
      if (a === 'done') onExit();
    };
  }

  load();
  return () => t.destroy();
}

function destsOf(chess) {
  const dests = new Map();
  for (const m of chess.moves({ verbose: true })) {
    if (!dests.has(m.from)) dests.set(m.from, []);
    if (!dests.get(m.from).includes(m.to)) dests.get(m.from).push(m.to);
  }
  return dests;
}

class EndgameTrainer {
  constructor(el, { onFinish }) {
    this.el = el;
    this.onFinish = onFinish;
    this.cg = Chessground(el.board, {
      coordinates: true,
      animation: { enabled: true, duration: 200 },
      premovable: { enabled: false },
      drawable: { enabled: false },
      highlight: { lastMove: true, check: true },
      movable: { free: false, showDests: true, events: { after: (o, d) => this.userMove(o, d) } },
    });
    this.token = 0;
    this.ref = null;
    // 반박 보기 중 키보드: → / 스페이스 = 다음, ← = 이전, R = 다시 시도
    this.onKey = (e) => {
      if (!this.ref || e.ctrlKey || e.metaKey || e.altKey || e.target.closest?.('input, select, textarea')) return;
      if (e.key === 'ArrowRight' || e.key === ' ') { e.preventDefault(); this.refStep(1); }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); this.refStep(-1); }
      else if (e.key === 'r' || e.key === 'R') { e.preventDefault(); this.retry(); }
    };
    document.addEventListener('keydown', this.onKey);
  }

  destroy() { this.token++; this.ref = null; document.removeEventListener('keydown', this.onKey); this.cg.destroy(); }

  hintControls() {
    this.el.controls.innerHTML = `<button class="btn" data-a="hint">모르겠음 (정답 보기)</button>`;
    this.el.controls.onclick = (e) => { if (e.target.closest('button')?.dataset.a === 'hint') this.hint(); };
  }

  /** 이론 화면을 보여 주는 동안 보드를 멈춘다 */
  halt() {
    this.token++;
    this.done = true;
    this.el.log.innerHTML = '';
    this.el.info.textContent = '';
    this.cg.set({ lastMove: undefined, movable: { color: undefined, dests: new Map() }, drawable: { autoShapes: [] } });
  }

  async load(id, p) {
    this.token++;
    this.id = id;
    this.p = p;
    this.my = p.side;
    this.goal = GOAL_LEVEL[p.goal];
    this.chess = new Chess(p.fen);
    this.seen = new Map([[posKey(p.fen), 1]]);
    this.style = STYLES[Math.floor(Math.random() * STYLES.length)];
    this.mistakes = 0;
    this.plyMistakes = 0;
    this.myMoves = 0;
    this.done = false;
    this.last = undefined;
    this.el.log.innerHTML = '';
    this.el.info.textContent = '';
    this.ref = null;
    this.hintControls();
    this.cg.set({ orientation: COLOR[this.my], lastMove: undefined, drawable: { autoShapes: [] }, highlight: { custom: new Map() } });
    this.sync(false);
    try {
      const tb = await tablebase(this.chess.fen());
      const startLevel = this.chess.turn() === this.my ? atTurn(tb.category) : 2 - atTurn(tb.category);
      this.startDist = Math.abs(tb.dtm ?? tb.dtz ?? 0) || null;
      if (startLevel !== this.goal) this.el.info.textContent = '⚠️ 이 포지션의 테이블베이스 판정이 목표와 다릅니다. 데이터를 확인하세요.';
      else if (this.goal === 1) this.el.info.textContent = `상대 작전: ${this.style.name} (판마다 바뀌고, 예전에 안 둔 수를 먼저 시도합니다)`;
    } catch (err) {
      return this.status('테이블베이스에 연결하지 못했습니다: ' + err.message, 'bad');
    }
    this.next();
  }

  sync(movable) {
    const turn = COLOR[this.chess.turn()];
    this.cg.set({
      fen: this.chess.fen(), turnColor: turn, lastMove: this.last,
      check: this.chess.inCheck() ? turn : false,
      movable: movable ? { color: turn, dests: destsOf(this.chess) } : { color: undefined, dests: new Map() },
    });
  }

  /** 지금 포지션이 몇 번째 나왔는지 기록 */
  bump() {
    const k = posKey(this.chess.fen());
    this.seen.set(k, (this.seen.get(k) || 0) + 1);
  }

  status(text, kind = '') { this.el.status.textContent = text; this.el.status.className = 'status ' + kind; }

  log(san, mine, note = '') {
    const li = document.createElement('li');
    li.className = mine ? 'mine' : 'theirs';
    li.innerHTML = '<b></b> <span></span>';
    li.querySelector('b').textContent = san;
    li.querySelector('span').textContent = note;
    this.el.log.appendChild(li);
    this.el.log.scrollTop = this.el.log.scrollHeight;
  }

  /** 다음 차례 진행: 끝났는지 보고, 내 차례면 기다리고, 상대 차례면 상대가 둔다 */
  async next() {
    if (this.checkEnd()) return;
    const tok = this.token;
    if (this.chess.turn() === this.my) {
      this.plyMistakes = 0;
      this.tbNow = null;
      this.sync(true);
      this.status(`당신 차례입니다. 목표: ${GOAL_TEXT[this.p.goal]}`, 'ask');
      try { this.tbNow = await tablebase(this.chess.fen()); } catch (err) { this.status(err.message, 'bad'); }
      return;
    }
    this.sync(false);
    this.status('상대가 생각합니다…');
    let mv;
    try { mv = await this.chooseOpponent(); } catch (err) { return this.status(err.message, 'bad'); }
    if (tok !== this.token || !mv) return;
    await new Promise((ok) => setTimeout(ok, store.settings.delay));
    if (tok !== this.token) return;
    memAdd(this.id, posKey(this.chess.fen()), mv.uci);
    const m = this.chess.move({ from: mv.uci.slice(0, 2), to: mv.uci.slice(2, 4), promotion: mv.uci[4] });
    this.last = [m.from, m.to];
    this.bump();
    this.log(m.san, false);
    this.next();
  }

  /** 상대 수 고르기. 상대 시점 결과가 좋은 수 우선, 같으면 모드에 따라 */
  async chooseOpponent() {
    const tb = await tablebase(this.chess.fen());
    const moves = tb.moves.map((m) => ({ ...m, lv: afterMove(m.category) }));
    const bestLv = Math.max(...moves.map((m) => m.lv));
    const cands = moves.filter((m) => m.lv === bestLv);
    // 상대가 이기는 중(내 실수가 되돌려지지 않은 경우): 가장 빨리 이긴다
    if (bestLv === 2) return cands.sort((a, b) => dist(a) - dist(b))[0];
    // 상대가 무승부를 지키며 공격하는 중(내 목표가 비기기): 아득바득 이기려고 둔다
    if (bestLv === 1 && this.goal === 1) return this.chooseAttack(cands);
    // 상대가 지는 중(내 목표가 이기기): 가장 오래 버틴다. 까다로운 모드면 내 정답 수가 가장 적게 남는 수
    // 같은 조건이면 예전 판에서 안 둔 수를 먼저 둔다(매번 다른 방어를 보게)
    const key = posKey(this.chess.fen());
    const novel = (c) => (memHas(this.id, key, c.uci) ? 0 : 1);
    cands.sort((a, b) => dist(b) - dist(a) || novel(b) - novel(a));
    if (cands.length === 1) return cands[0];
    if (store.settings.egOpp === 'best') {
      const longest = cands.filter((c) => dist(c) === dist(cands[0]));
      return longest.find((c) => novel(c)) || longest[0];
    }
    const top = cands.slice(0, 6);
    let pick = top[0], bestKey = Infinity;
    for (const c of top) {
      const g = new Chess(this.chess.fen());
      g.move({ from: c.uci.slice(0, 2), to: c.uci.slice(2, 4), promotion: c.uci[4] });
      if (g.isGameOver()) continue;
      const r = await tablebase(g.fen());
      const good = r.moves.filter((m) => afterMove(m.category) >= this.goal).length;
      const k = good - 0.5 * novel(c); // 정답 수가 적은 수, 같으면 새 수
      if (k < bestKey || (k === bestKey && dist(c) > dist(pick))) { bestKey = k; pick = c; }
    }
    return pick;
  }

  /**
   * 무승부 포지션에서 이기려는 쪽의 수: 사람처럼 끝까지 승격을 노린다.
   * 1) 재료를 내주지 않는다 2) 킹을 폰 곁에 두고 폰을 무방비로 두지 않는다 3) 안전하면 폰을 민다
   * 4) 같은 포지션을 되풀이하지 않는다(사람은 이기려 할 때 반복으로 비겨 주지 않는다)
   * 5) 까다로운 모드면 함정이 많은 수(내가 지는 응수가 많고 비기는 응수가 적은 수)와 약간의 무작위
   * 6) 판마다 작전(STYLES)을 바꾸고, 예전 판에서 이 포지션에서 둔 적 없는 수를 먼저 시도한다
   */
  async chooseAttack(cands) {
    const me = this.my, them = me === 'w' ? 'b' : 'w';
    const cheb = (a, b) => Math.max(Math.abs(a.charCodeAt(0) - b.charCodeAt(0)), Math.abs(+a[1] - +b[1]));
    const kingSq = (g, c) => g.board().flat().find((p) => p && p.type === 'k' && p.color === c)?.square;
    const rank = (sq, c) => (c === 'w' ? +sq[1] : 9 - +sq[1]);
    const st = this.style || STYLES[0];
    const key = posKey(this.chess.fen());
    let best = null, bestScore = -Infinity;
    for (const c of cands.slice(0, 14)) {
      const g = new Chess(this.chess.fen());
      const mv = g.move({ from: c.uci.slice(0, 2), to: c.uci.slice(2, 4), promotion: c.uci[4] });
      if (g.isGameOver()) continue;
      const r = await tablebase(g.fen());
      const hold = r.moves.filter((m) => afterMove(m.category) >= 1);
      const lose = r.moves.length - hold.length;
      let score = 0;
      // 1) 내가 결과를 지키면서 바로 잡을 수 있게 되면 큰 감점.
      //    '희생 시도' 작전은 정답이 1~2수뿐인 희생(내가 정확히 잡아야 하는 수)은 시도해 본다
      if (hold.some((m) => m.san.includes('x'))) score -= st.sac && hold.length <= 2 ? 120 : 1000;
      // 2) 가장 앞선 폰을 지킨다
      const pawns = g.board().flat().filter((p) => p && p.type === 'p' && p.color === them);
      if (pawns.length) {
        const lead = pawns.sort((a, b) => rank(b.square, them) - rank(a.square, them))[0].square;
        const myK = kingSq(g, me), theirK = kingSq(g, them);
        const defended = g.isAttacked(lead, them);
        if (!defended && cheb(myK, lead) <= 2) score -= 200;
        score -= st.kingNear * cheb(theirK, lead);
        // 3) 안전하게 폰을 민다
        if (mv.piece === 'p') score += st.push;
      }
      // 킹 침투: 상대 킹이 내 폰·기물 쪽으로 파고든다
      if (st.raid && mv.piece === 'k') {
        const targets = g.board().flat().filter((p) => p && p.color === me && p.type !== 'k');
        if (targets.length) score -= st.raid * Math.min(...targets.map((p) => cheb(kingSq(g, them), p.square)));
      }
      // 새 시도: 예전 판에서 이 포지션에서 둔 적 없는 수
      if (!memHas(this.id, key, c.uci)) score += 70;
      // 4) 반복 회피: 이미 나온 포지션으로 가면 감점, 3회째가 되는 수는 거의 고르지 않는다
      const rep = this.seen.get(posKey(g.fen())) || 0;
      if (rep >= 2) score -= 5000;
      else if (rep === 1) score -= 150;
      // 5) 함정: 내가 정답을 찾기 어려운 수(비기는 응수가 적을수록, 지는 응수가 많을수록)
      if (store.settings.egOpp !== 'best') {
        score += st.trap * (15 * lose - 10 * hold.length);
        if (hold.length === 1) score += 60 * st.trap; // 유일한 정답만 남기는 수
        score += Math.random() * 20;       // 매번 같은 수순이 되지 않게
      }
      if (score > bestScore) { bestScore = score; best = c; }
    }
    return best || cands[0];
  }

  goodMoves() {
    if (!this.tbNow) return [];
    const good = this.tbNow.moves.filter((m) => afterMove(m.category) >= this.goal);
    // 이기기 목표면 가장 빠른 수부터
    return this.goal === 2 ? good.sort((a, b) => dist(a) - dist(b)) : good;
  }

  async userMove(orig, dest) {
    if (this.done || this.chess.turn() !== this.my) return;
    const piece = this.chess.get(orig);
    const promo = piece?.type === 'p' && (dest[1] === '8' || dest[1] === '1') ? 'q' : undefined;
    const uci = orig + dest + (promo || '');
    if (!this.tbNow) { try { this.tbNow = await tablebase(this.chess.fen()); } catch (err) { return this.status(err.message, 'bad'); } }
    const tbm = this.tbNow.moves.find((m) => m.uci === uci);
    const lv = tbm ? afterMove(tbm.category) : -1;
    if (lv < this.goal) {
      this.mistakes++;
      this.plyMistakes++;
      this.cg.setAutoShapes([]);
      return this.startRefutation(uci, lv, tbm);
    }
    this.cg.setAutoShapes([]);
    const m = this.chess.move({ from: orig, to: dest, promotion: promo });
    this.last = [m.from, m.to];
    this.bump();
    this.myMoves++;
    // 이기기 목표에서 가장 빠른 수보다 많이 느리면 알려준다
    const best = this.goodMoves()[0];
    const slow = this.goal === 2 && best && dist(tbm) > dist(best) + 10;
    this.log(m.san, true, slow ? '느림: 더 빠른 수가 있음' : '');
    this.status(this.plyMistakes ? '맞았습니다 (오답 있었음).' : '좋습니다.', 'ok');
    this.next();
  }

  // ── 반박 보기: 틀린 수 다음에 어떻게 되는지 테이블베이스 최선 수순으로 한 수씩 보여 준다 ──
  startRefutation(uci, lv, tbm) {
    const g = new Chess(this.chess.fen());
    const m = g.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] });
    const what = lv === 1 ? '무승부가 됩니다' : '집니다';
    this.ref = { lv, idx: 0, busy: false, end: null,
      plies: [{ san: m.san, uci, fen: g.fen(), mine: true, note: `그 수는 ${what}. 이후 진행을 보세요.`, eval: tbm ? this.evalText(tbm, g.turn()) : '' }] };
    if (g.isGameOver()) this.ref.end = this.overText(g);
    this.cg.set({ movable: { color: undefined, dests: new Map() } });
    this.el.controls.onclick = (e) => {
      const a = e.target.closest('button')?.dataset.a;
      if (a === 'ref-prev') this.refStep(-1);
      if (a === 'ref-next') this.refStep(1);
      if (a === 'ref-end') this.refToEnd();
      if (a === 'retry') this.retry();
      const p = e.target.closest('[data-p]');
      if (p) this.refShow(+p.dataset.p);
    };
    this.refShow(0);
  }

  /** 수 m을 둔 뒤 차례인 쪽(turn) 기준 판정을 내 시점의 말로 */
  evalText(m, turn) {
    const lvMe = turn === this.my ? atTurn(m.category) : 2 - atTurn(m.category);
    const d = m.dtm != null ? `메이트까지 ${Math.abs(m.dtm)}반수` : m.dtz ? `승격·잡기까지 ${Math.abs(m.dtz)}반수` : '';
    const res = lvMe === 2 ? '내가 이김' : lvMe === 0 ? '내가 짐' : '무승부';
    return `테이블베이스: ${res}${lvMe !== 1 && d ? ` (${d})` : ''}`;
  }

  /** 반박 수순의 다음 수: 이득 보는 쪽은 가장 빨리, 손해 보는 쪽은 가장 오래 버티는 수 */
  async refExtend() {
    const r = this.ref;
    const last = r.plies[r.plies.length - 1];
    const g = new Chess(last.fen);
    if (g.isGameOver()) { r.end = this.overText(g); return false; }
    if (r.plies.length >= REF_MAX) { r.end = '여기까지만 보여 줍니다. 판정은 바뀌지 않습니다.'; return false; }
    const tok = this.token;
    const tb = await tablebase(g.fen());
    if (tok !== this.token || this.ref !== r) return false;
    const moves = tb.moves.map((m) => ({ ...m, lv: afterMove(m.category) }));
    const bestLv = Math.max(...moves.map((m) => m.lv));
    const c = moves.filter((m) => m.lv === bestLv);
    const pick = bestLv === 2 ? c.sort((a, b) => dist(a) - dist(b))[0] : bestLv === 0 ? c.sort((a, b) => dist(b) - dist(a))[0] : c[0];
    const mv = g.move({ from: pick.uci.slice(0, 2), to: pick.uci.slice(2, 4), promotion: pick.uci[4] });
    const mine = mv.color === this.my;
    const notes = [];
    if (!mine && r.plies.length === 1) notes.push('상대의 반박');
    if (mv.captured) notes.push(`${PIECE_KO[mv.captured]} 잡음`);
    if (mv.promotion) notes.push(`${PIECE_KO[mv.promotion]}으로 승격`);
    if (g.isCheckmate()) notes.push('체크메이트');
    else if (g.inCheck()) notes.push('체크');
    if (mine) notes.push(bestLv === 0 ? '내 최선(가장 오래 버팀)' : '내 최선');
    if (g.isGameOver()) r.end = this.overText(g);
    r.plies.push({ san: mv.san, uci: pick.uci, fen: g.fen(), mine, note: `${mv.san}${notes.length ? ' — ' + notes.join(' · ') : ''}`, eval: this.evalText(pick, g.turn()) });
    return true;
  }

  overText(g) {
    if (g.isCheckmate()) return g.turn() === this.my ? '체크메이트: 내가 졌습니다.' : '체크메이트.';
    if (g.isStalemate()) return '스테일메이트: 무승부.';
    if (g.isInsufficientMaterial()) return '메이트할 재료가 없음: 무승부.';
    return '끝.';
  }

  async refStep(d) {
    const r = this.ref;
    if (!r || r.busy) return;
    if (d < 0) return this.refShow(Math.max(0, r.idx - 1));
    if (r.idx < r.plies.length - 1) return this.refShow(r.idx + 1);
    if (r.end) return;
    r.busy = true;
    this.status('다음 수를 계산합니다…');
    try { await this.refExtend(); } catch (err) { r.busy = false; return this.status(err.message, 'bad'); }
    r.busy = false;
    if (this.ref === r) this.refShow(r.plies.length - 1);
  }

  async refToEnd() {
    const r = this.ref;
    if (!r || r.busy) return;
    r.busy = true;
    this.status('끝까지 계산합니다…');
    try {
      while (this.ref === r && !r.end && await this.refExtend());
    } catch (err) { r.busy = false; return this.status(err.message, 'bad'); }
    r.busy = false;
    if (this.ref === r) this.refShow(r.plies.length - 1);
  }

  refShow(i) {
    const r = this.ref;
    r.idx = i;
    const p = r.plies[i];
    const g = new Chess(p.fen);
    this.cg.set({ fen: p.fen, lastMove: [p.uci.slice(0, 2), p.uci.slice(2, 4)], turnColor: COLOR[g.turn()],
      check: g.inCheck() ? COLOR[g.turn()] : false, movable: { color: undefined, dests: new Map() },
      highlight: { custom: i === 0 ? new Map([[p.uci.slice(2, 4), 'wrong']]) : new Map() } });
    const atEnd = i === r.plies.length - 1 && !!r.end;
    this.status(`${i === 0 ? '틀린 수 ' + p.san : `${i}수 뒤`}: ${i === 0 ? p.note : p.note}${atEnd ? ` · ${r.end}` : ''}`, 'bad');
    this.el.controls.innerHTML = `
      <div class="ref">
        <div class="ref-line">${r.plies.map((x, k) => `<span data-p="${k}" class="${k === i ? 'on ' : ''}${x.mine ? 'mine' : 'theirs'}">${esc(x.san)}</span>`).join(' ')}${r.end ? ' <span class="muted">■</span>' : ''}</div>
        <div class="small muted">${esc(p.eval || '')}</div>
        <div class="row gap">
          <button class="btn" data-a="ref-prev" ${i === 0 ? 'disabled' : ''}>◀</button>
          <button class="btn primary" data-a="ref-next" ${atEnd ? 'disabled' : ''}>다음 ▶</button>
          <button class="btn" data-a="ref-end" ${r.end ? 'disabled' : ''}>끝까지</button>
          <button class="btn" data-a="retry">다시 시도</button>
        </div>
        <p class="small muted">→·스페이스: 다음 · ←: 이전 · R: 다시 시도</p>
      </div>`;
  }

  /** 틀리기 전 포지션으로 돌아가 다시 둔다 */
  retry() {
    if (!this.ref) return;
    this.ref = null;
    this.hintControls();
    this.cg.set({ lastMove: this.last, highlight: { custom: new Map() } });
    this.sync(true);
    if (this.plyMistakes >= 2) {
      this.showArrows();
      this.status('정답 수를 화살표로 보여줍니다. 직접 두세요.', 'bad');
    } else this.status('다시 생각해 보세요.', 'ask');
  }

  showArrows() {
    this.cg.setAutoShapes(this.goodMoves().slice(0, 3).map((m) => ({ orig: m.uci.slice(0, 2), dest: m.uci.slice(2, 4), brush: 'green' })));
  }

  hint() {
    if (this.done || this.ref || this.chess.turn() !== this.my) return;
    if (this.plyMistakes < 2) { this.mistakes++; this.plyMistakes = 2; }
    this.showArrows();
    this.status('정답 수를 화살표로 보여줍니다. 직접 두세요.', 'bad');
  }

  /** 끝났으면 결과를 알리고 true */
  checkEnd() {
    const c = this.chess;
    let success = null, reason = '';
    if (c.isCheckmate()) {
      success = c.turn() !== this.my; reason = success ? '체크메이트!' : '체크메이트 당했습니다.';
    } else if (c.isStalemate()) { success = this.goal === 1; reason = '스테일메이트'; }
    else if (c.isInsufficientMaterial()) { success = this.goal === 1; reason = '메이트할 재료가 없음'; }
    else if (c.isThreefoldRepetition()) { success = this.goal === 1; reason = this.goal === 1 ? '3회 반복으로 무승부' : '3회 반복: 진전이 없었습니다'; }
    else if (+c.fen().split(' ')[4] >= 100) { success = this.goal === 1; reason = '50수 규칙'; }
    else if (this.goal === 1 && this.myMoves >= (store.settings.egHold || 20)) { success = true; reason = `${this.myMoves}수를 버텼습니다`; }
    if (success === null) return false;
    this.done = true;
    this.sync(false);
    this.el.controls.innerHTML = '';
    this.status(success ? `성공: ${reason}` : `실패: ${reason}`, success ? 'ok' : 'bad');
    this.onFinish({ id: this.id, success, mistakes: this.mistakes, myMoves: this.myMoves, startDist: this.startDist, reason });
    return true;
  }
}

export { egRec, isDue as egIsDue, STAGE_LABELS };
