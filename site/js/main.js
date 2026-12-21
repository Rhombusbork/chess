// 화면 전환, 대시보드, 코스 탐색, 드릴, 설정
import { store, setSetting, setCursor, fromCursor, touchStudy, lastStudy, exportJSON, importJSON, resetAll, pruneLines } from './storage.js';
import * as srs from './srs.js';
import { LineTrainer } from './trainer.js';
import { renderEndgameHome, renderEndgamePractice, freshEndgames } from './endgame.js';
import { renderLessonHome, renderLesson, renderIdea } from './lessons.js';
import { renderChecksHome, renderChecksPractice } from './checks.js';

const app = document.getElementById('app');
let DATA = null;          // lines.json
let trainer = null;       // 현재 연습 화면의 LineTrainer
let session = null;       // 진행 중인 세션
let EG = null;            // endgames.json (없으면 null)
let egIds = null;         // 진행 중인 엔드게임 세션의 포지션 목록
let egCleanup = null;     // 엔드게임 연습 화면 정리 함수
let LS = null;            // lessons.json (없으면 null)
let egBack = '#/endgame'; // 엔드게임 연습을 끝내면 돌아갈 곳
let CK = null;            // checks.json ("이 수 둬도 될까?" 드릴, 없으면 null)
let ckItems = null;       // 진행 중인 드릴 문제 목록

const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const allIds = () => DATA.courses.flatMap((c) => c.chapters.flatMap((ch) => ch.lines));
const courseOf = (id) => DATA.courses.find((c) => c.id === id);
const chapterOf = (id) => DATA.courses.flatMap((c) => c.chapters).find((ch) => ch.id === id);
const badge = (l) => `<span class="badge s-${esc(l.structure)}">구조 ${esc(l.structure)}</span>${l.memorize ? '<span class="badge warn" title="암기 필요">⚠️</span>' : ''}${l.frequency ? `<span class="badge freq" title="분기 수의 빈도 (Lichess 2000+)">${esc(l.frequency)}</span>` : ''}`;

function stageText(id) {
  const r = srs.rec(id);
  if (!r) return '<span class="muted">새 라인</span>';
  return `${r.stage}단계 · ${srs.isDue(id) ? '<b class="due">복습 필요</b>' : srs.relTime(r.due)}`;
}

// ── 라우팅 ──
function route() {
  app.onchange = null;
  if (trainer) { trainer.destroy(); trainer = null; }
  if (egCleanup) { egCleanup(); egCleanup = null; }
  const [, page, arg] = (location.hash || '#/').split('/');
  document.querySelectorAll('nav a').forEach((a) => a.classList.toggle('on', a.getAttribute('href') === `#/${page || ''}`));
  if (page === 'practice' && session) return renderPractice();
  session = null;
  if (page === 'eg-practice' && egIds && EG) {
    touchStudy('endgame');
    egCleanup = renderEndgamePractice(app, EG, egIds, () => { location.hash = egBack; }, LS);
    return;
  }
  egIds = null;
  if (page === 'check-practice' && ckItems && CK) {
    egCleanup = renderChecksPractice(app, CK, ckItems, () => { location.hash = '#/check'; });
    return;
  }
  ckItems = null;
  if (page === 'check') return renderCheckRoute();
  if (page === 'endgame') { egBack = '#/endgame'; return renderEndgameRoute(arg && decodeURIComponent(arg)); }
  if (page === 'learn') return renderLearnRoute(arg && decodeURIComponent(arg));
  if (page === 'browse') return renderBrowse(arg && decodeURIComponent(arg));
  if (page === 'line' && DATA.lines[arg]) return startSession('view', [arg]);
  if (page === 'drill') return renderDrill();
  if (page === 'settings') return renderSettings();
  renderDashboard();
}

// ── 엔드게임 ──
function startEndgame(ids) {
  if (!ids.length) return;
  egIds = [...ids];
  if (location.hash !== '#/eg-practice') location.hash = '#/eg-practice';
  else route();
}

function renderEndgameRoute(id) {
  document.querySelector('nav a[href="#/endgame"]')?.classList.add('on');
  if (!EG) {
    app.innerHTML = '<p class="bad">data/endgames.json을 읽지 못했습니다. <code>python3 scripts/build_endgames.py</code>를 먼저 실행하세요.</p>';
    return;
  }
  if (id && EG.positions[id]) return startEndgame([id]);
  renderEndgameHome(app, EG, startEndgame, LS);
}

// ── 이 수 둬도 될까? ──
function renderCheckRoute() {
  if (!CK) {
    app.innerHTML = '<p class="bad">data/checks.json을 읽지 못했습니다. <code>.venv/bin/python scripts/check_drill.py</code>를 먼저 실행하세요.</p>';
    return;
  }
  renderChecksHome(app, CK, (items) => {
    if (!items.length) return;
    ckItems = items;
    location.hash = '#/check-practice';
  });
}

// ── 엔드게임 지식 ──
function renderLearnRoute(id) {
  if (!LS) {
    app.innerHTML = '<p class="bad">data/lessons.json을 읽지 못했습니다. <code>python3 scripts/build_lessons.py</code>를 먼저 실행하세요.</p>';
    return;
  }
  if (!id) return renderLessonHome(app, LS);
  touchStudy('endgame');
  egBack = '#/learn/' + encodeURIComponent(id);
  if (id.startsWith('idea-')) return renderIdea(app, LS, id.slice(5), EG, startEndgame);
  egCleanup = renderLesson(app, LS, id, EG, startEndgame);
}

// ── 대시보드 ──
function renderDashboard() {
  const ids = allIds();
  const now = Date.now();
  const due = ids.filter((id) => srs.isDue(id, now)).sort((a, b) => srs.rec(a).due - srs.rec(b).due);
  const fresh = fromCursor(ids, 'opening', srs.isNew); // 마지막으로 공부한 라인 바로 다음 새 라인부터
  const quota = srs.newQuota();
  const learnN = Math.min(quota, fresh.length);
  const nextDue = ids.map(srs.rec).filter((r) => r && r.due > now).sort((a, b) => a.due - b.due)[0];
  const top = srs.topMistakes(DATA.lines);
  // 최근에 엔드게임을 공부했으면 새로 배울 자리에 이어서 할 엔드게임을 보여 준다
  const egFresh = EG && lastStudy() === 'endgame' ? freshEndgames(EG, LS) : [];
  const egNext = egFresh.length > 0;

  app.innerHTML = `
    ${srs.recording() ? '' : `<p class="banner">기록 안 함 모드입니다. 학습·복습을 해도 복습 일정과 오답 기록이 바뀌지 않습니다. 저장하려면 오른쪽 위에서 <b>기록 켜기</b>를 누르세요.</p>`}
    <section class="cards">
      <div class="card big">
        <div class="num">${due.length}</div><div>오늘 복습할 라인</div>
        <button class="btn primary" data-a="review" ${due.length ? '' : 'disabled'}>복습 시작</button>
        ${!due.length && nextDue ? `<p class="muted small">다음 복습: ${srs.relTime(nextDue.due)}</p>` : ''}
      </div>
      ${egNext ? `<div class="card big">
        <div class="num">${egFresh.length}</div><div>새로 배울 엔드게임</div>
        <button class="btn" data-a="learn-eg">이어서 학습</button>
        <p class="small">다음: <b>${esc(EG.positions[egFresh[0]].name)}</b></p>
        <p class="muted small">최근에 엔드게임을 공부해서 엔드게임을 보여 줍니다 · <a href="#/endgame">엔드게임 목록</a></p>
      </div>` : `<div class="card big">
        <div class="num">${learnN}</div><div>새로 배울 라인</div>
        <button class="btn" data-a="learn" ${learnN ? '' : 'disabled'}>학습 시작</button>
        ${fresh.length ? `<p class="small">다음: <b>${esc(DATA.lines[fresh[0]].name)}</b></p>` : ''}
        <p class="muted small">남은 새 라인 ${fresh.length}개 · 오늘 한도 ${store.settings.newPerDay - quota}/${store.settings.newPerDay}</p>
      </div>`}
      ${flowCard()}
    </section>
    <h2>코스별 진행</h2>
    <section class="courses">${DATA.courses.map(courseProgress).join('')}</section>
    <h2>자주 틀리는 포지션</h2>
    ${top.length ? `<ol class="mistakes">${top.map((m) => {
      const l = DATA.lines[m.lineId], mv = l.moves[m.ply];
      return `<li><div><b>${esc(l.name)}</b><br><span class="muted small">${esc((mv?.num || '').replace(/\.+$/, ''))}수째 · 오답 ${m.count}회</span></div>
        <button class="btn small" data-a="mistake" data-key="${esc(m.key)}">여기부터 연습</button></li>`;
    }).join('')}</ol>` : '<p class="muted">아직 없습니다.</p>'}
    <p class="muted small foot">데이터 빌드: ${esc(DATA.generated)} · 라인 ${ids.length}개</p>`;

  app.onchange = (e) => {
    const t = e.target;
    if (t.name === 'flow-course') {
      const on = [...app.querySelectorAll('input[name=flow-course]:checked')].map((x) => x.value);
      setSetting('flowCourses', on.length === DATA.courses.length ? null : on);
    } else if (t.name === 'flowNew' || t.name === 'flowQuiet') setSetting(t.name, t.checked);
    else return;
    app.querySelector('.flow-card').outerHTML = flowCard();
  };
  app.onclick = (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.a === 'review') startSession('review', due);
    if (b.dataset.a === 'learn') startSession('learn', fresh.slice(0, learnN));
    if (b.dataset.a === 'learn-eg') { egBack = '#/'; startEndgame(egFresh); }
    if (b.dataset.a === 'flow') startFlow();
    if (b.dataset.a === 'mistake') {
      const m = store.mistakes[b.dataset.key];
      startSession('mistake', [m.lineId], { startPly: m.ply, key: b.dataset.key });
    }
  };
}

// ── 연속 연습: 여러 코스를 이어서, 버튼 없이 수만 ──
const flowCourseIds = () => store.settings.flowCourses || DATA.courses.map((c) => c.id);

/** 연속 연습 순서: 복습할 라인(급한 순) → (선택) 새 라인 → 나머지 배운 라인(무작위) */
function flowQueue(exclude = new Set()) {
  const cs = new Set(flowCourseIds());
  const ids = allIds().filter((id) => cs.has(DATA.lines[id].course) && !exclude.has(id));
  const now = Date.now();
  const due = ids.filter((id) => srs.isDue(id, now)).sort((a, b) => srs.rec(a).due - srs.rec(b).due);
  const fresh = store.settings.flowNew ? fromCursor(ids, 'opening', srs.isNew).slice(0, srs.newQuota()) : [];
  const rest = shuffle(ids.filter((id) => !srs.isNew(id) && !srs.isDue(id, now)));
  return [...due, ...fresh, ...rest];
}

function flowCard() {
  const sel = new Set(flowCourseIds());
  const q = flowQueue();
  const s = store.settings;
  return `<div class="card big flow-card">
    <div class="num">${q.length}</div><div>연속 연습 <span class="muted small">(주석 없이 라인을 이어서)</span></div>
    <div class="flow-courses">${DATA.courses.map((c) => `<label><input type="checkbox" name="flow-course" value="${esc(c.id)}" ${sel.has(c.id) ? 'checked' : ''}> ${esc(c.name)}</label>`).join('')}</div>
    <label class="chk"><input type="checkbox" name="flowQuiet" ${s.flowQuiet ? 'checked' : ''}> 주석 숨기기</label>
    <label class="chk"><input type="checkbox" name="flowNew" ${s.flowNew ? 'checked' : ''}> 새 라인도 섞기 (처음엔 보여주기)</label>
    <button class="btn primary" data-a="flow" ${q.length ? '' : 'disabled'}>연속 연습 시작</button>
    <p class="muted small">복습할 라인 먼저, 그다음 배운 라인을 섞어서 끝없이. 완벽하면 바로 다음 라인.</p>
  </div>`;
}

function startFlow() {
  const q = flowQueue();
  if (q.length) startSession('flow', q, { quiet: store.settings.flowQuiet, done: 0 });
}

/** 연속 연습 큐가 끝나 가면 배운 라인을 다시 섞어 붙인다 (방금 한 라인은 뒤로) */
function refillFlow() {
  if (session.i < session.ids.length - 1) return true;
  const recent = new Set(session.ids.slice(-Math.min(5, session.ids.length)));
  let more = flowQueue(recent);
  if (!more.length) more = flowQueue();
  more = more.filter((id) => !srs.isNew(id) || store.settings.flowNew);
  const cur = session.ids[session.i];
  if (more.length > 1 && more[0] === cur) more.push(more.shift()); // 방금 한 라인을 바로 다시 하지 않게
  session.ids.push(...more);
  return session.i < session.ids.length - 1;
}

function courseProgress(c) {
  const ids = c.chapters.flatMap((ch) => ch.lines);
  const buckets = new Array(srs.MAX_STAGE + 1).fill(0); // 0 = 새 라인
  ids.forEach((id) => buckets[srs.rec(id)?.stage || 0]++);
  const seg = buckets.map((n, i) => n ? `<i class="st${i}" style="flex:${n}" title="${i ? `${i}단계 (${srs.STAGE_LABELS[i - 1]})` : '새 라인'}: ${n}"></i>` : '').join('');
  const learned = ids.length - buckets[0];
  return `<a class="course" href="#/browse/${encodeURIComponent(c.id)}">
    <div class="row"><b>${esc(c.name)}</b><span class="muted small">${c.color === 'w' ? '백' : '흑'} · ${learned}/${ids.length} 라인</span></div>
    <div class="stagebar">${seg}</div></a>`;
}

// ── 코스 탐색 ──
function renderBrowse(courseId) {
  const courses = courseId ? DATA.courses.filter((c) => c.id === courseId) : DATA.courses;
  app.innerHTML = `
    ${courseId ? '<a href="#/browse" class="small">← 전체 코스</a>' : ''}
    ${courses.map((c) => `
      <h2>${esc(c.name)} <span class="muted small">(${c.color === 'w' ? '백' : '흑'})</span></h2>
      ${c.chapters.map((ch) => `
        <details class="chapter" open>
          <summary><b>${esc(ch.name)}</b> <span class="muted small">${ch.lines.length}라인</span>
            <button class="btn small" data-a="drill-ch" data-ch="${esc(ch.id)}">챕터 드릴</button></summary>
          <ul class="lines">${ch.lines.map((id) => {
            const l = DATA.lines[id];
            return `<li><a href="#/line/${id}">${esc(l.name)}</a> ${badge(l)}<span class="small st">${stageText(id)}</span></li>`;
          }).join('')}</ul>
        </details>`).join('')}`).join('')}`;
  app.onclick = (e) => {
    const b = e.target.closest('button[data-a=drill-ch]');
    if (!b) return;
    e.preventDefault();
    startSession('drill', shuffle([...chapterOf(b.dataset.ch).lines]));
  };
}

// ── 드릴 ──
function renderDrill() {
  const opts = (arr) => arr.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join('');
  app.innerHTML = `
    <h2>드릴</h2>
    <p class="muted">일정과 상관없이 무작위로 연습합니다. 결과는 복습 일정(SRS)에 반영하지 않습니다.</p>
    <form class="form" id="drill">
      <label>코스 <select name="course"><option value="">전체</option>${opts(DATA.courses.map((c) => [c.id, c.name]))}</select></label>
      <label>챕터 <select name="chapter"><option value="">전체</option></select></label>
      <label>구조 <select name="structure"><option value="">전체</option>${opts([['A', 'A: KIA e5 쐐기'], ['B', 'B: 프렌치 어드밴스'], ['C', 'C: KID 닫힌 중앙'], ['기타', '기타']])}</select></label>
      <label><input type="checkbox" name="memo"> ⚠️ 암기 필요 라인만</label>
      <label>라인 수 <input type="number" name="n" min="1" max="100" value="10"></label>
      <p class="muted small" id="drill-count"></p>
      <button class="btn primary">드릴 시작</button>
    </form>`;
  const f = app.querySelector('#drill');
  const pick = () => {
    const v = Object.fromEntries(new FormData(f));
    return allIds().filter((id) => {
      const l = DATA.lines[id];
      return (!v.course || l.course === v.course) && (!v.chapter || l.chapter === v.chapter)
        && (!v.structure || l.structure === v.structure) && (!v.memo || l.memorize);
    });
  };
  const refresh = () => {
    const c = courseOf(f.course.value);
    const keep = f.chapter.value;
    f.chapter.innerHTML = '<option value="">전체</option>' + (c ? opts(c.chapters.map((ch) => [ch.id, ch.name])) : '');
    if (c?.chapters.some((ch) => ch.id === keep)) f.chapter.value = keep;
    app.querySelector('#drill-count').textContent = `조건에 맞는 라인 ${pick().length}개`;
  };
  f.onchange = refresh;
  refresh();
  f.onsubmit = (e) => {
    e.preventDefault();
    const ids = shuffle(pick()).slice(0, Math.max(1, +f.n.value || 10));
    if (ids.length) startSession('drill', ids);
  };
}

function shuffle(a) {
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

// ── 설정 ──
function renderSettings() {
  const s = store.settings;
  app.innerHTML = `
    <h2>설정</h2>
    <form class="form" id="settings">
      <label>하루 새 라인 수 <input type="number" name="newPerDay" min="0" max="100" value="${s.newPerDay}"></label>
      <label>상대 수 자동 진행 지연 (ms) <input type="number" name="delay" min="0" max="3000" step="100" value="${s.delay}"></label>
      <label><input type="checkbox" name="sound" ${s.sound ? 'checked' : ''}> 소리</label>
      <label><input type="checkbox" name="tryFirst" ${s.tryFirst ? 'checked' : ''}> 새 라인 학습 때 수부터 둬 보기 (보여주기 건너뛰기)</label>
      <label><input type="checkbox" name="record" ${s.record ? 'checked' : ''}> 기록 모드 (복습 일정과 오답을 저장). 끄면 연습만 하고 아무것도 저장하지 않는다.</label>
    </form>
    <h2>데이터</h2>
    <p class="muted small">진행 기록은 이 브라우저(localStorage)에만 저장됩니다. 다른 기기로 옮기려면 내보내기 → 가져오기를 쓰세요.</p>
    <div class="row gap">
      <button class="btn" data-a="export">내보내기</button>
      <label class="btn">가져오기<input type="file" accept="application/json,.json" hidden></label>
      <button class="btn danger" data-a="reset">초기화</button>
    </div>
    <p id="msg" class="small"></p>`;
  const f = app.querySelector('#settings');
  const msg = app.querySelector('#msg');
  f.onchange = (e) => {
    const t = e.target;
    setSetting(t.name, t.type === 'checkbox' ? t.checked : Math.max(0, +t.value || 0));
    renderRecordToggle();
    msg.textContent = '저장했습니다.';
  };
  app.querySelector('input[type=file]').onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    if (!confirm('지금 기록을 파일 내용으로 덮어씁니다. 계속할까요?')) return;
    try { await importJSON(file); msg.textContent = '가져왔습니다.'; renderSettings(); }
    catch (err) { msg.textContent = '가져오기 실패: ' + err.message; }
  };
  app.onclick = (e) => {
    const a = e.target.closest('button')?.dataset.a;
    if (a === 'export') exportJSON();
    if (a === 'reset' && confirm('모든 진행 기록을 지웁니다. 되돌릴 수 없습니다. 먼저 내보내기를 권장합니다. 계속할까요?')) {
      resetAll(); renderSettings(); app.querySelector('#msg').textContent = '초기화했습니다.';
    }
  };
}

// ── 연습 세션 ──
// kind: review | learn | drill | mistake | view
const KIND_TITLE = { review: '복습', learn: '학습', drill: '드릴', mistake: '오답 포지션 연습', view: '라인 보기', flow: '연속 연습' };

function startSession(kind, ids, extra = {}) {
  if (!ids.length) return;
  touchStudy('opening');
  session = { kind, ids, i: 0, results: [], ...extra };
  if (location.hash !== '#/practice') location.hash = '#/practice';
  else route();
}

function renderPractice() {
  app.onclick = null;
  app.innerHTML = `
    <div class="practice">
      <div class="board-col">
        <div class="session-bar"><b>${KIND_TITLE[session.kind]}</b><span id="sess-n" class="muted small"></span>
          ${session.kind === 'flow' ? `<button class="btn small" id="quiet-btn">${session.quiet ? '주석 보기' : '주석 숨기기'}</button>` : ''}
          <a href="#/" class="small">그만하기</a></div>
        <div class="board-wrap"><div id="board" class="cg-wrap"></div></div>
        <div id="status" class="status"></div>
        <div id="controls" class="controls"></div>
      </div>
      <aside class="panel">
        <div class="line-head"><div id="line-name"></div><div id="badges"></div>
          <div class="progress" id="progress"></div></div>
        <div id="comment" class="comment"><div class="c-head"></div><div class="c-body"></div></div>
        <ol id="log" class="log"></ol>
        <div id="result"></div>
      </aside>
    </div>`;
  const $ = (id) => app.querySelector('#' + id);
  trainer = new LineTrainer(
    { board: $('board'), comment: $('comment'), log: $('log'), progress: $('progress'), status: $('status'), controls: $('controls') },
    { onFinish: lineFinished, onShowDone: () => runLine('test') },
  );
  const qb = $('quiet-btn');
  if (qb) qb.onclick = () => {
    session.quiet = !session.quiet;
    setSetting('flowQuiet', session.quiet);
    trainer.setQuiet(session.quiet);
    qb.textContent = session.quiet ? '주석 보기' : '주석 숨기기';
    qb.blur();
  };
  runLine();
}

function currentLine() {
  const id = session.ids[session.i];
  return { ...DATA.lines[id], _id: id };
}

function runLine(forceMode) {
  const line = currentLine();
  app.querySelector('#sess-n').textContent = session.kind === 'flow'
    ? `${session.done}라인 완료${line.color === 'w' ? ' · 백' : ' · 흑'} · ${courseOf(line.course).name}`
    : session.ids.length > 1 ? `${session.i + 1} / ${session.ids.length}` : '';
  app.querySelector('#line-name').textContent = line.name;
  app.querySelector('#badges').innerHTML = badge(line) + ` <span class="small muted">${line.color === 'w' ? '백' : '흑'}으로</span>`;
  app.querySelector('#result').innerHTML = '';
  const newInFlow = session.kind === 'flow' && srs.isNew(line._id);
  const showFirst = ((session.kind === 'learn' || newInFlow) && !store.settings.tryFirst) || session.kind === 'view';
  const mode = forceMode || (showFirst ? 'show' : 'test');
  trainer.load(line, { mode, startPly: session.kind === 'mistake' ? session.startPly : 0, quiet: session.kind === 'flow' && session.quiet && !newInFlow });
}

function lineFinished({ mistakes, perfect, line }) {
  const id = line._id;
  const wasNew = srs.isNew(id);
  const kind = session.retry ? (session.kind === 'mistake' ? 'mistake' : 'drill') : session.kind;
  let note = '';
  if (!srs.recording()) {
    note = '기록 안 함 모드: 결과를 저장하지 않았습니다.';
  } else if (kind === 'review') {
    srs.grade(id, perfect);
    const r = srs.rec(id);
    note = perfect ? `${r.stage}단계로 올라감 · 다음 복습 ${srs.relTime(r.due)}` : `1단계로 내려감 · 다음 복습 ${srs.relTime(r.due)}`;
  } else if (kind === 'flow' && srs.isDue(id)) {
    srs.grade(id, perfect);
    const r = srs.rec(id);
    note = perfect ? `${r.stage}단계로 올라감 · 다음 복습 ${srs.relTime(r.due)}` : `1단계로 내려감 · 다음 복습 ${srs.relTime(r.due)}`;
  } else if (kind === 'flow' && !srs.isNew(id)) {
    note = '복습 시기 전이라 일정은 그대로입니다.';
  } else if (kind === 'learn' || ((kind === 'view' || kind === 'flow') && srs.isNew(id))) {
    srs.introduce(id);
    note = `복습 일정에 추가됨 · 첫 복습 ${srs.relTime(srs.rec(id).due)}`;
  } else if (kind === 'mistake' && perfect) {
    const m = store.mistakes[session.key];
    if (m && --m.count <= 0) srs.clearMistake(session.key);
    note = '이 포지션의 오답 횟수를 하나 줄였습니다.';
  } else {
    note = '드릴 결과는 복습 일정에 반영하지 않습니다.';
  }
  session.results.push({ id, mistakes });
  if (session.kind === 'learn' || session.kind === 'view') setCursor('opening', id);
  if (session.kind === 'flow') {
    session.done++;
    app.querySelector('#sess-n').textContent = `${session.done}라인 완료`;
    if (wasNew) setCursor('opening', id); // 연속 연습에서 배운 새 라인도 학습 순서에 반영
  }
  const last = session.kind === 'flow' ? !refillFlow() : session.i >= session.ids.length - 1;
  const follow = last ? followingLine(id) : null;
  const res = app.querySelector('#result');
  res.innerHTML = `
    <div class="result ${perfect ? 'ok' : 'bad'}">
      <b>${perfect ? '완벽' : `오답 ${mistakes}개`}</b>
      <p class="small">${esc(note)}</p>
      <div class="row gap">
        <button class="btn" data-a="retry">다시 (드릴)</button>
        ${!last ? '<button class="btn primary" data-a="next" title="→ / Space">다음 라인 →</button>'
          : follow ? `<button class="btn primary" data-a="follow" title="→ / Space">다음: ${esc(DATA.lines[follow].name)} →</button>`
          : '<button class="btn primary" data-a="done" title="→ / Space">끝내기</button>'}
      </div>
    </div>`;
  if (last) res.insertAdjacentHTML('beforeend', summary());
  if (session.kind === 'flow' && perfect && !last) {
    // 완벽하면 버튼 없이 다음 라인으로 (마지막 계획 한 줄은 잠깐 보여 준다)
    const s = session, i = s.i;
    setTimeout(() => { if (session === s && s.i === i && trainer) res.querySelector('[data-a=next]')?.click(); }, 1200);
  }
  if (matchMedia('(max-width: 859px)').matches) res.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  res.onclick = (e) => {
    const b = e.target.closest('button');
    b?.blur();
    const a = b?.dataset.a;
    if (a === 'next') { session.i++; session.retry = false; runLine(); }
    if (a === 'follow') {
      // 같은 세션에 이어 붙인다. 새 라인이면 학습, 이미 배운 라인이면 보기로
      session.kind = srs.isNew(follow) ? 'learn' : 'view';
      session.ids.push(follow); session.i++; session.retry = false; runLine();
    }
    if (a === 'retry') { session.retry = true; runLine('test'); }
    if (a === 'done') location.hash = '#/';
  };
}

/** 학습·보기 세션이 끝났을 때 이어서 할 라인: 코스 순서상 바로 다음 (학습 중이면 다음 새 라인) */
function followingLine(id) {
  if (session.kind !== 'learn' && session.kind !== 'view') return null;
  const ids = allIds();
  const after = ids.slice(ids.indexOf(id) + 1);
  return (session.kind === 'learn' ? after.find(srs.isNew) : after[0]) || null;
}

function summary() {
  if (session.results.length < 2) return '';
  const perfect = session.results.filter((r) => !r.mistakes).length;
  return `<p class="small muted">세션 결과: ${session.results.length}라인 중 완벽 ${perfect}개</p>`;
}

// ── 기록 모드 토글 (머리글) ──
function renderRecordToggle() {
  const b = document.getElementById('rec-toggle');
  const on = srs.recording();
  b.classList.toggle('on', on);
  b.textContent = on ? '● 기록 중' : '○ 기록 안 함';
  b.title = on ? '눌러서 기록 끄기: 연습만 하고 저장하지 않음' : '눌러서 기록 켜기: 복습 일정과 오답을 저장';
  b.setAttribute('aria-pressed', on);
}

// ── 키보드: → / Space = 다음 수 또는 다음 라인, ← = 이전 수 ──
function onKey(e) {
  if (!trainer || !session || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.target.closest?.('input, select, textarea')) return;
  const k = e.key;
  if (!['ArrowRight', 'ArrowLeft', ' '].includes(k)) return;
  let handled = trainer.key(k);
  if (!handled && k !== 'ArrowLeft') {
    const btn = app.querySelector('.result [data-a=next], .result [data-a=follow], .result [data-a=done]');
    if (btn) { btn.click(); handled = true; }
  }
  if (handled) e.preventDefault();
  else if (k === ' ') e.preventDefault(); // 연습 화면에서 스페이스로 페이지가 내려가지 않게
}

// ── 시작 ──
async function init() {
  try {
    const res = await fetch('data/lines.json', { cache: 'no-cache' });
    if (!res.ok) throw new Error(res.status);
    DATA = await res.json();
    const n = pruneLines(Object.keys(DATA.lines || {}));
    if (n) console.info(`레퍼토리에서 바뀌거나 빠진 라인의 기록 ${n}개를 정리함`);
  } catch (e) {
    app.innerHTML = `<p class="bad">data/lines.json을 읽지 못했습니다 (${esc(e.message)}). <code>python3 scripts/build_data.py</code>를 먼저 실행하세요.</p>`;
    return;
  }
  try {
    const r = await fetch('data/endgames.json', { cache: 'no-cache' });
    if (r.ok) EG = await r.json();
  } catch { /* 엔드게임 데이터가 없어도 오프닝 트레이너는 동작한다 */ }
  try {
    const r = await fetch('data/lessons.json', { cache: 'no-cache' });
    if (r.ok) LS = await r.json();
  } catch { /* 레슨 데이터가 없어도 나머지는 동작한다 */ }
  try {
    const r = await fetch('data/checks.json', { cache: 'no-cache' });
    if (r.ok) CK = await r.json();
  } catch { /* 드릴 데이터가 없어도 나머지는 동작한다 */ }
  addEventListener('hashchange', route);
  document.getElementById('rec-toggle').onclick = () => {
    setSetting('record', !store.settings.record);
    renderRecordToggle();
    if (!session) route(); // 연습 중이 아니면 화면을 다시 그린다(배너, 설정 체크박스)
  };
  renderRecordToggle();
  addEventListener('keydown', onKey);
  route();
}
init();
