// "이 수 둬도 되나?" 드릴 (docs/improvement_plan.md S7)
// 내 대국에서 실제로 둔 수를 보여 주고 안전/위험을 판정한다. 위험하면 상대의 응징 수까지 직접 둔다.
// 퍼즐과 달리 답이 있는지 모르는 상태를 만들려고 안전한 수와 위험한 수를 섞는다. 데이터: scripts/check_drill.py
import { Chess } from '../vendor/chess.js';
import { Chessground } from '../vendor/chessground.min.js';
import { store, save, setSetting } from './storage.js';
import { INTERVALS, MAX_STAGE, recording } from './srs.js';

const COLOR = { w: 'white', b: 'black' };
const SESSION = 10;
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const pct = (x) => `${Math.round(x)}%`;
const sec = (ms) => `${(ms / 1000).toFixed(1)}초`;
const PHASE = { opening: '오프닝', middlegame: '미들게임', endgame: '엔드게임' };
const SRC_OPTS = [['all', '섞기'], ['mine', '내 대국'], ['lichess', '다른 사람 대국']];
const srcOf = (x) => x.src || 'mine';
/** 지금 출처 설정에 맞는 문제들 */
const pool = (D) => { const s = store.settings.checkSrc || 'all'; return s === 'all' ? D.items : D.items.filter((x) => srcOf(x) === s); };

function destsOf(chess) {
  const dests = new Map();
  for (const m of chess.moves({ verbose: true })) {
    if (!dests.has(m.from)) dests.set(m.from, []);
    if (!dests.get(m.from).includes(m.to)) dests.get(m.from).push(m.to);
  }
  return dests;
}

const recOf = (id) => store.checks[id];
const isDue = (id, now = Date.now()) => { const r = recOf(id); return !!r && r.stage > 0 && r.due <= now; };

/** 결과 기록: 처음 맞히면 끝(stage 0), 틀리면 4시간 뒤부터 간격 반복, 복습에서 맞히면 다음 단계 */
function record(id, ok, ms) {
  if (!recording()) return;
  const now = Date.now();
  const r = store.checks[id] || { seen: 0, wrong: 0, stage: 0, due: 0, ms: 0 };
  const review = r.stage > 0;
  r.seen++;
  r.ms += ms;
  r.last = now;
  if (!ok) { r.wrong++; r.stage = 1; r.due = now + INTERVALS[0]; }
  else if (review) {
    r.stage = r.stage >= MAX_STAGE ? 0 : r.stage + 1;
    r.due = r.stage ? now + INTERVALS[r.stage - 1] : 0;
  }
  r.ok = ok;
  store.checks[id] = r;
  save();
}

function pickSession(D) {
  const now = Date.now();
  const due = pool(D).filter((x) => isDue(x.id, now)).sort((a, b) => recOf(a.id).due - recOf(b.id).due);
  const fresh = pool(D).filter((x) => !recOf(x.id));
  for (let i = fresh.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [fresh[i], fresh[j]] = [fresh[j], fresh[i]]; }
  return [...due, ...fresh].slice(0, SESSION);
}

function summary(D) {
  const P = pool(D);
  const recs = P.map((x) => recOf(x.id)).filter(Boolean);
  const seen = recs.length;
  const firstOk = recs.filter((r) => r.seen - r.wrong > 0 && r.wrong === 0).length;
  const byKind = (unsafe) => {
    const rs = P.filter((x) => x.unsafe === unsafe).map((x) => recOf(x.id)).filter(Boolean);
    return rs.length ? `${pct((rs.filter((r) => r.wrong === 0).length / rs.length) * 100)} (${rs.length}문제)` : '-';
  };
  const due = P.filter((x) => isDue(x.id)).length;
  const waiting = P.filter((x) => recOf(x.id)?.stage > 0).length;
  return { seen, firstOk, due, waiting, unsafeRate: byKind(true), safeRate: byKind(false) };
}

export function renderChecksHome(app, D, start) {
  const s = summary(D);
  const fresh = pool(D).filter((x) => !recOf(x.id)).length;
  const cur = store.settings.checkSrc || 'all';
  const sources = D.sources || [{ id: 'mine', label: D.source, ...D.stats }];
  app.innerHTML = `
    ${recording() ? '' : `<p class="banner">기록 안 함 모드입니다. 틀린 문제가 복습으로 돌아오지 않습니다. 저장하려면 오른쪽 위에서 <b>기록 켜기</b>를 누르세요.</p>`}
    <h2>이 수 둬도 될까?</h2>
    <p>실전에서 <b>사람이 실제로 둔 수</b>예요(내 대국, 그리고 비슷한 레이팅 사람들의 Lichess 대국). 안전한 수와 큰 실수였던 수가 섞여 있고, 어느 쪽인지 알려 주지 않아요.
       위험하다고 답하면 <b>상대의 응징 수를 직접</b> 둬야 정답이에요.</p>
    <div class="comment"><div class="c-head">매 수 루틴</div>
      <div class="c-body">답하기 전에 그 수를 둔 뒤 <b>상대의 체크 → 잡기 → 위협</b>을 하나씩 손가락(마우스)으로 짚어 보세요. 실전에서도 같은 순서로 확인해요.</div></div>
    <div class="controls ck-src">${SRC_OPTS.filter(([id]) => id === 'all' || sources.some((x) => x.id === id)).map(([id, label]) =>
      `<button class="btn small ${id === cur ? 'primary' : ''}" data-src="${id}">${label}</button>`).join('')}</div>
    <section class="cards">
      <div class="card big">
        <div class="num">${s.due}</div><div>다시 볼 문제</div>
        <p class="muted small">틀린 문제는 4시간, 1일, 3일 … 뒤에 다시 나와요 (대기 ${s.waiting}개)</p>
      </div>
      <div class="card big">
        <div class="num">${fresh}</div><div>안 푼 문제</div>
        <button class="btn primary" data-a="start" ${s.due + fresh ? '' : 'disabled'}>${SESSION}문제 시작</button>
      </div>
      <div class="card">
        <div>푼 문제 <b>${s.seen}</b>개</div>
        <div class="small">위험한 수 잡아내기: <b>${s.unsafeRate}</b></div>
        <div class="small">안전한 수 알아보기: <b>${s.safeRate}</b></div>
      </div>
    </section>
    <p class="muted small foot">${sources.map((x) => `${esc(x.label)}: 위험 ${x.unsafe}개(평범한 포지션 ${x.unsafeQuiet}) · 안전 ${x.safe}개`).join('<br>')}<br>데이터 ${esc(D.generated)}</p>`;
  app.onclick = (e) => {
    const b = e.target.closest('button');
    if (b?.dataset.src) { setSetting('checkSrc', b.dataset.src); return renderChecksHome(app, D, start); }
    if (b?.dataset.a === 'start') start(pickSession(D));
  };
}

export function renderChecksPractice(app, D, items, onExit) {
  app.innerHTML = `
    <div class="session-bar"><b>이 수 둬도 될까?</b> <span class="muted" id="ck-count"></span><a href="#/check">그만하기</a></div>
    <div class="practice">
      <div class="board-wrap"><div id="ck-board"></div></div>
      <div class="panel">
        <div id="ck-q"></div>
        <div class="status" id="ck-status"></div>
        <div class="controls" id="ck-ctl"></div>
        <div id="ck-res"></div>
      </div>
    </div>`;
  const $ = (id) => app.querySelector('#' + id);
  const cg = Chessground($('ck-board'), {
    coordinates: true,
    animation: { enabled: true, duration: 250 },
    premovable: { enabled: false },
    drawable: { enabled: false },
    highlight: { lastMove: true, check: true },
    movable: { free: false, showDests: true, events: { after: (o, d) => onUserMove(o, d) } },
  });
  let i = 0, it = null, chess = null, t0 = 0, ms = 0, answer = null, pvAt = 0, pvBoards = [];
  const results = [];

  const status = (t, cls = '') => { const s = $('ck-status'); s.textContent = t; s.className = 'status ' + cls; };
  const arrow = (uci, brush) => ({ orig: uci.slice(0, 2), dest: uci.slice(2, 4), brush });
  const show = (fen, opts = {}) => {
    const g = new Chess(fen);
    cg.set({ fen, turnColor: COLOR[g.turn()], check: g.inCheck() ? COLOR[g.turn()] : false,
      movable: { color: undefined, dests: new Map() }, lastMove: undefined, drawable: { autoShapes: [] }, ...opts });
  };

  function load() {
    if (i >= items.length) return finish();
    it = items[i];
    answer = null;
    chess = new Chess(it.fen);
    $('ck-count').textContent = `${i + 1} / ${items.length}${recOf(it.id)?.stage > 0 ? ' · 복습' : ''}`;
    cg.set({ orientation: COLOR[it.color] });
    show(it.fen, { drawable: { autoShapes: [arrow(it.uci, 'blue')] } });
    const who = srcOf(it) === 'lichess' ? `${it.elo ?? ''} 레이팅 사람의 대국` : '내 대국';
    $('ck-q').innerHTML = `<p class="muted small">${who}${it.phase ? ' · ' + PHASE[it.phase] : ''}</p>
      <p>${it.color === 'w' ? '백' : '흑'} 차례. 파란 화살표 <b>${esc(it.san)}</b>를 두려고 해요.</p>
      <p class="muted small">상대의 체크 → 잡기 → 위협을 짚어 보고 답하세요.</p>`;
    status('');
    $('ck-res').innerHTML = '';
    $('ck-ctl').innerHTML = `<button class="btn primary" data-a="safe">둬도 된다</button><button class="btn danger" data-a="unsafe">위험하다</button>`;
    t0 = performance.now();
  }

  function afterMine() {
    const g = new Chess(it.fen);
    const m = g.move({ from: it.uci.slice(0, 2), to: it.uci.slice(2, 4), promotion: it.uci[4] || 'q' });
    return { g, m };
  }

  function answerSafe() {
    answer = 'safe';
    ms = performance.now() - t0;
    grade(!it.unsafe);
  }

  function answerUnsafe() {
    answer = 'unsafe';
    ms = performance.now() - t0;
    const { g, m } = afterMine();
    chess = g;
    cg.set({ fen: g.fen(), lastMove: [m.from, m.to], turnColor: COLOR[g.turn()], check: g.inCheck() ? COLOR[g.turn()] : false,
      drawable: { autoShapes: [] }, movable: { color: COLOR[g.turn()], dests: destsOf(g) } });
    status('상대는 어떻게 응징하나요? 상대 수를 두세요.', 'ask');
    $('ck-ctl').innerHTML = `<button class="btn small" data-a="giveup">모르겠다</button>`;
  }

  function onUserMove(orig, dest) {
    const mv = chess.move({ from: orig, to: dest, promotion: 'q' });
    if (!mv) return;
    cg.set({ movable: { color: undefined, dests: new Map() } });
    const hit = it.refute.some((u) => u.slice(0, 4) === orig + dest);
    if (!it.unsafe) return grade(false, `${mv.san}에도 버틸 수 있어요.`);
    grade(hit, hit ? null : `${mv.san}로는 부족해요.`);
  }

  function grade(ok, note) {
    record(it.id, ok, ms);
    results.push({ ok, unsafe: it.unsafe, critical: it.critical, ms });
    $('ck-ctl').innerHTML = '';
    const verdict = it.unsafe
      ? `<b class="bad">위험한 수</b> · 승률 ${pct(it.before)} → ${pct(it.after)}`
      : `<b class="ok">안전한 수</b> · 승률 ${pct(it.before)} → ${pct(it.after)}`;
    const head = ok ? (answer === 'unsafe' ? '정답! 응징 수까지 찾았어요.' : '정답!')
      : answer === 'safe' ? '놓쳤어요. 상대에게 응징 수가 있어요.'
      : it.unsafe ? '위험은 봤지만 응징 수가 달라요.' : '실제로는 안전한 수예요.';
    status(head, ok ? 'ok' : 'bad');
    const facts = [
      verdict,
      it.unsafe ? (it.critical ? '정답이 사실상 하나뿐인 중요 포지션' : '<b>평범해 보이는 포지션</b>') : '',
      it.spent != null ? `실전에서 ${it.spent}초 만에 둠 · 지금 판단 ${sec(ms)}` : `지금 판단 ${sec(ms)}`,
      it.afterCapture ? '상대가 방금 잡은 직후' : it.afterCheck ? '상대가 방금 체크한 직후' : '',
      note || '',
      it.unsafe || it.bestUci !== it.uci ? `최선수: <b>${esc(it.bestSan)}</b> (초록 화살표)` : '',
    ].filter(Boolean);
    // 수순: 내 수 → 상대 최선 응수 → … (pv)
    pvBoards = [{ fen: it.fen, last: null }];
    const g2 = new Chess(it.fen);
    const m0 = g2.move({ from: it.uci.slice(0, 2), to: it.uci.slice(2, 4), promotion: it.uci[4] || 'q' });
    pvBoards.push({ fen: g2.fen(), last: [m0.from, m0.to], san: m0.san });
    for (const san of it.pv) {
      const m = g2.move(san);
      if (!m) break;
      pvBoards.push({ fen: g2.fen(), last: [m.from, m.to], san: m.san });
    }
    pvAt = it.unsafe ? Math.min(2, pvBoards.length - 1) : 1;
    $('ck-res').innerHTML = `
      <div class="result ${ok ? 'ok' : 'bad'}">
        ${facts.map((f) => `<p>${f}</p>`).join('')}
        <p class="small">수순 (← →로 넘기기): <span id="ck-pv"></span></p>
        <div class="controls"><button class="btn small" data-a="prev">← 이전</button><button class="btn small" data-a="next">다음 →</button></div>
      </div>
      <div class="controls"><button class="btn primary" data-a="go">다음 문제</button></div>`;
    drawPv();
  }

  function drawPv() {
    const b = pvBoards[pvAt];
    const shapes = pvAt === 0 ? [arrow(it.uci, 'red'), ...(it.bestUci !== it.uci ? [arrow(it.bestUci, 'green')] : [])] : [];
    show(b.fen, { lastMove: b.last || undefined, drawable: { autoShapes: shapes } });
    const sans = pvBoards.slice(1).map((x, k) => (k + 1 === pvAt ? `<b>${esc(x.san)}</b>` : esc(x.san)));
    $('ck-pv').innerHTML = sans.join(' ');
  }

  function finish() {
    cg.set({ movable: { color: undefined, dests: new Map() } });
    const n = results.length, ok = results.filter((r) => r.ok).length;
    const bad = results.filter((r) => r.unsafe), safe = results.filter((r) => !r.unsafe);
    const med = (xs) => { const s = [...xs].sort((a, b) => a - b); return s.length ? s[Math.floor(s.length / 2)] : 0; };
    $('ck-q').innerHTML = `<h3>${n}문제 중 ${ok}개 정답</h3>
      <p>위험한 수 잡아내기 ${bad.filter((r) => r.ok).length}/${bad.length} · 안전한 수 알아보기 ${safe.filter((r) => r.ok).length}/${safe.length}</p>
      <p class="muted small">판단 시간 중앙값 ${sec(med(results.map((r) => r.ms)))}. 틀린 문제는 복습으로 다시 나와요.</p>`;
    status('');
    $('ck-res').innerHTML = '';
    $('ck-ctl').innerHTML = `<button class="btn primary" data-a="again">${SESSION}문제 더</button><button class="btn" data-a="exit">목록으로</button>`;
  }

  app.onclick = (e) => {
    const a = e.target.closest('button')?.dataset.a;
    if (!a) return;
    if (a === 'safe' && !answer) answerSafe();
    else if (a === 'unsafe' && !answer) answerUnsafe();
    else if (a === 'giveup') { cg.set({ movable: { color: undefined, dests: new Map() } }); grade(false, null); }
    else if (a === 'prev') { pvAt = Math.max(0, pvAt - 1); drawPv(); }
    else if (a === 'next') { pvAt = Math.min(pvBoards.length - 1, pvAt + 1); drawPv(); }
    else if (a === 'go') { i++; load(); }
    else if (a === 'again') { items = pickSession(D); i = 0; results.length = 0; if (items.length) load(); else onExit(); }
    else if (a === 'exit') onExit();
  };
  const onKey = (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (!answer && (e.key === 's' || e.key === 'S')) answerSafe();
    else if (!answer && (e.key === 'd' || e.key === 'D')) answerUnsafe();
    else if (answer && $('ck-pv') && e.key === 'ArrowLeft') { pvAt = Math.max(0, pvAt - 1); drawPv(); }
    else if (answer && $('ck-pv') && e.key === 'ArrowRight') { pvAt = Math.min(pvBoards.length - 1, pvAt + 1); drawPv(); }
    else if (answer && e.key === 'Enter') app.querySelector('[data-a=go],[data-a=again]')?.click();
  };
  document.addEventListener('keydown', onKey);
  load();
  return () => { document.removeEventListener('keydown', onKey); cg.destroy(); };
}
