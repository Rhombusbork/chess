// 엔드게임 지식 레슨 (data/lessons.json, 원본 endgames/lessons/*.md)
// 책에서 배우는 원리 + 테이블베이스로 검증한 예시 보드 + 엔드게임 트레이너 연습 포지션
import { Chessground } from '../vendor/chessground.min.js';
import { store, save, setCursor, fromCursor } from './storage.js';

const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const GOAL_TEXT = { win: '이기기', draw: '비기기' };

function readMark(id) {
  return store.lessons[id]?.read;
}

const chips = (L, ids) => (ids || []).map((x) => {
  const idea = L.ideas.find((i) => i.id === x);
  return idea ? `<a class="idea-chip" href="#/learn/idea-${esc(x)}" title="${esc(idea.rule)}"><b>${esc(x)}</b> ${esc(idea.name)}</a>` : '';
}).join('');

const card = (L, l) => `
  <a class="lesson-card${readMark(l.id) ? ' read' : ''}" href="#/learn/${esc(l.id)}">
    <div class="row"><b>${esc(l.id)} · ${esc(l.title)}</b>${readMark(l.id) ? '<span class="small muted">읽음 ✓</span>' : ''}</div>
    <div class="small muted">${esc(l.rule)}</div>
    ${l.ideas?.length && l.ideas.length < 6 ? `<div class="chips">${l.ideas.map((x) => `<span class="idea-dot">${esc(x)}</span>`).join('')}</div>` : ''}
  </a>`;

const practiceOf = (l) => l.blocks.filter((b) => b.type === 'practice').map((b) => b.id);

export function renderLessonHome(app, L) {
  const groups = [];
  for (const l of L.lessons) {
    let g = groups.find((x) => x.name === l.group);
    if (!g) groups.push((g = { name: l.group, items: [] }));
    g.items.push(l);
  }
  const done = L.lessons.filter((l) => readMark(l.id)).length;
  const nextId = fromCursor(L.lessons.map((l) => l.id), 'lesson', (id) => !readMark(id))[0];
  const nextL = L.lessons.find((l) => l.id === nextId);
  app.onclick = null;
  app.innerHTML = `
    <h2>엔드게임 지식</h2>
    <p class="muted small">포지션을 외우지 않고 <b>여섯 가지 아이디어</b>를 여러 엔드게임에서 반복해서 봅니다. 원리는 책(Silman, de la Villa, Shereshevsky, Carlsen·Howell, Smerdon)에서 가져왔고,
      예시 수순은 모두 테이블베이스·Stockfish로 검증했습니다. 레슨 끝의 연습은 엔드게임 트레이너에서 바로 둘 수 있습니다.</p>
    <section class="idea-grid">${L.ideas.map((i) => {
      const n = L.lessons.filter((l) => l.ideas.includes(i.id) && l.ideas.length < 6).length;
      return `<a class="idea-card" href="#/learn/idea-${esc(i.id)}"><div class="idea-sym">${esc(i.id)}</div>
        <div><b>${esc(i.name)}</b><div class="small muted">${esc(i.rule)}</div><div class="small">레슨 ${n}개</div></div></a>`;
    }).join('')}</section>
    <p class="small">읽은 레슨 ${done} / ${L.lessons.length}
      ${nextL ? ` · <a class="btn primary small" href="#/learn/${esc(nextL.id)}">이어서: ${esc(nextL.id)} · ${esc(nextL.title)} →</a>` : ''}</p>
    ${groups.map((g) => `
      <section class="lesson-group">
        <h3>${esc(g.name)}</h3>
        <div class="lesson-list">${g.items.map((l) => card(L, l)).join('')}</div>
      </section>`).join('')}
    <p class="muted small foot">데이터 빌드: ${esc(L.generated)}</p>`;
}

/** 아이디어 하나: 설명 + 그 아이디어가 나오는 모든 레슨 + 모든 연습 */
export function renderIdea(app, L, ideaId, EG, startEndgame) {
  const idea = L.ideas.find((i) => i.id === ideaId);
  if (!idea) { location.hash = '#/learn'; return; }
  const ls = L.lessons.filter((l) => l.ideas.includes(ideaId) && l.ideas.length < 6);
  // 레슨 연습 + 이론·실전 포지션 중 이 아이디어가 붙은 것 (같은 아이디어를 여러 재료에서 반복)
  const pids = [...new Set([...ls.flatMap(practiceOf),
    ...Object.entries(EG?.positions || {}).filter(([, p]) => (p.ideas || []).includes(ideaId)).map(([k]) => k)])]
    .filter((p) => EG?.positions[p]);
  app.onclick = null;
  app.innerHTML = `
    <article class="lesson">
      <p class="small"><a href="#/learn">← 엔드게임 지식</a> · 핵심 아이디어</p>
      <h2><span class="idea-sym inline">${esc(idea.id)}</span> ${esc(idea.name)}</h2>
      <div class="rule"><span class="c-head">한 줄 규칙</span><div>${esc(idea.rule)}</div></div>
      <div class="lesson-text">${idea.html}</div>
      <h3>이 아이디어가 나오는 레슨 (${ls.length})</h3>
      <p class="small muted">같은 아이디어가 재료만 바꿔 다시 나옵니다. 순서대로 보면서 "여기서는 이 아이디어가 어떻게 쓰이나"를 말해 봅니다.</p>
      <div class="lesson-list">${ls.map((l) => card(L, l)).join('')}</div>
      <div class="row gap lesson-nav">
        <button class="btn primary" data-a="mix" ${pids.length ? '' : 'disabled'}>이 아이디어 연습 섞어서 (10개)</button>
        <span class="small muted">전체 ${pids.length}개 중 무작위 10개: 레슨 연습 + 이론·실전 포지션</span>
      </div>
      <p class="small muted">섞어서 두면 어느 레슨의 포지션인지 모르는 채로 아이디어를 꺼내 써야 합니다. 이것이 개념을 새기는 가장 좋은 방법입니다.</p>
    </article>`;
  app.onclick = (e) => {
    if (e.target.closest('button')?.dataset.a === 'mix') {
      const mixed = [...pids].sort(() => Math.random() - 0.5).slice(0, 10);
      startEndgame(mixed);
    }
  };
  window.scrollTo(0, 0);
}

/** 수를 넘겨 보는 작은 보드 */
function mountBoard(el, block) {
  const view = el.querySelector('.lb-board');
  const note = el.querySelector('.lb-note');
  const list = el.querySelector('.lb-moves');
  let ply = 0;
  const cg = Chessground(view, {
    fen: block.fen, orientation: block.orientation, viewOnly: true, coordinates: true,
    animation: { enabled: true, duration: 200 }, drawable: { enabled: false },
  });
  function show(n) {
    ply = Math.max(0, Math.min(block.moves.length, n));
    const m = block.moves[ply - 1];
    cg.set({ fen: m ? m.fen : block.fen, lastMove: m ? [m.uci.slice(0, 2), m.uci.slice(2, 4)] : undefined,
      check: false, turnColor: (m ? m.fen : block.fen).split(' ')[1] === 'w' ? 'white' : 'black' });
    note.textContent = m ? (m.comment || '') : (block.caption || '');
    list.querySelectorAll('[data-p]').forEach((s) => s.classList.toggle('on', +s.dataset.p === ply));
    const pv = el.querySelector('[data-k="prev"]'), nx = el.querySelector('[data-k="next"]');
    if (pv) pv.disabled = ply === 0;
    if (nx) nx.disabled = ply === block.moves.length;
  }
  el.onclick = (e) => {
    const b = e.target.closest('[data-k],[data-p]');
    if (!b) return;
    if (b.dataset.p) return show(+b.dataset.p);
    const k = b.dataset.k;
    show(k === 'start' ? 0 : k === 'prev' ? ply - 1 : k === 'next' ? ply + 1 : block.moves.length);
  };
  show(0);
  return cg;
}

function boardHtml(block, k) {
  let moves = '';
  block.moves.forEach((m, i) => {
    const [, side, , , , n] = m.fen.split(' ');
    const white = side === 'b'; // 둔 뒤 흑 차례 → 백이 둔 수
    const num = white ? `${n}. ` : i === 0 ? `${n - 1}… ` : '';
    moves += `<span class="mv${m.bad ? ' badmv' : ''}${m.comment ? ' cm' : ''}" data-p="${i + 1}">${num}${esc(m.san)}</span> `;
  });
  return `
    <figure class="lesson-board" data-b="${k}">
      <div class="lb-wrap"><div class="lb-board cg-wrap"></div></div>
      <figcaption>
        <div class="lb-moves small">${moves || '<span class="muted">수순 없음 (포지션만)</span>'}</div>
        ${block.moves.length ? `<div class="controls lb-ctl">
          <button class="btn small" data-k="start" title="처음">«</button><button class="btn small" data-k="prev">◀</button>
          <button class="btn small" data-k="next">▶</button><button class="btn small" data-k="end" title="끝">»</button></div>` : ''}
        <div class="lb-note comment"></div>
      </figcaption>
    </figure>`;
}

export function renderLesson(app, L, id, EG, startEndgame) {
  const i = L.lessons.findIndex((l) => l.id === id);
  const l = L.lessons[i];
  if (!l) { location.hash = '#/learn'; return () => {}; }
  const prev = L.lessons[i - 1], next = L.lessons[i + 1];
  const practiceIds = practiceOf(l);
  // 이 레슨을 이론으로 삼는 실전·내 대국 포지션 (엔드게임 데이터의 lessons 태그)
  const related = Object.entries(EG?.positions || {})
    .filter(([pid, p]) => (p.lessons || []).includes(l.id) && !practiceIds.includes(pid)).map(([pid]) => pid);
  const allIds = [...practiceIds.filter((p) => EG?.positions[p]), ...related];
  app.onclick = null;
  app.innerHTML = `
    <article class="lesson">
      <p class="small"><a href="#/learn">← 엔드게임 지식</a> · <span class="muted">${esc(l.group)}</span></p>
      <h2>${esc(l.id)} · ${esc(l.title)}</h2>
      ${l.ideas.length ? `<div class="chips">${chips(L, l.ideas)}</div>` : ''}
      <div class="rule"><span class="c-head">한 줄 규칙</span><div>${esc(l.rule)}</div></div>
      ${l.blocks.map((b, k) => {
        if (b.type === 'html') return `<div class="lesson-text">${b.html}</div>`;
        if (b.type === 'board') return boardHtml(b, k);
        const ok = EG && EG.positions[b.id];
        return `<div class="lesson-practice">
          <div><b>연습</b> ${esc(b.name.replace(/^\S+: /, ''))}
            <span class="badge ${b.goal === 'win' ? 's-A' : 's-C'}">${b.side === 'w' ? '백' : '흑'}으로 ${GOAL_TEXT[b.goal]}</span></div>
          <div class="small muted">${esc(b.method)}</div>
          <button class="btn primary small" data-practice="${esc(b.id)}" ${ok ? '' : 'disabled title="엔드게임 데이터에 없음"'}>테이블베이스 상대로 둬 보기</button>
        </div>`;
      }).join('')}
      ${related.length ? `<h3>이 이론을 쓰는 실전 포지션 (${related.length})</h3>
        <p class="small muted">위의 원리를 실제 대국 포지션에 적용합니다. 사람들이 실제로 결과를 놓친 포지션입니다.</p>
        <ul class="lines">${related.map((pid) => {
          const p = EG.positions[pid];
          return `<li><a href="#/endgame/${esc(pid)}">${esc(p.name)}</a>
            <span class="badge ${p.goal === 'win' ? 's-A' : 's-C'}">${p.side === 'w' ? '백' : '흑'}으로 ${GOAL_TEXT[p.goal]}</span>
            <div class="small muted">${esc(p.method)}</div></li>`;
        }).join('')}</ul>` : ''}
      ${l.sources.length ? `<div class="sources small muted"><b>출처</b><ul>${l.sources.map((s) => `<li>${esc(s)}</li>`).join('')}</ul></div>` : ''}
      <div class="row gap lesson-nav">
        ${prev ? `<a class="btn" href="#/learn/${esc(prev.id)}">← ${esc(prev.id)}</a>` : '<span></span>'}
        <button class="btn${readMark(l.id) ? '' : ' primary'}" data-a="read">${readMark(l.id) ? '읽음 ✓ (취소)' : '다 읽음'}</button>
        ${allIds.length > 1 ? `<button class="btn" data-a="all">이 테마 연습 ${allIds.length}개 모두</button>` : ''}
        ${next ? `<a class="btn${readMark(l.id) ? ' primary' : ''}" data-next href="#/learn/${esc(next.id)}">다음: ${esc(next.id)} →</a>` : '<span></span>'}
      </div>
    </article>`;
  const boards = [];
  app.querySelectorAll('.lesson-board').forEach((el) => boards.push(mountBoard(el, l.blocks[+el.dataset.b])));
  app.onclick = (e) => {
    const b = e.target.closest('button');
    if (!b || b.closest('.lesson-board')) return;
    if (b.dataset.practice) startEndgame([b.dataset.practice]);
    if (b.dataset.a === 'all') {
      store.lessons[l.id] = { ...(store.lessons[l.id] || {}), read: store.lessons[l.id]?.read || Date.now() };
      save();
      startEndgame(allIds);
    }
    if (b.dataset.a === 'read') {
      if (readMark(l.id)) delete store.lessons[l.id];
      else { store.lessons[l.id] = { read: Date.now() }; setCursor('lesson', l.id); }
      save();
      app.querySelector('[data-next]')?.classList.toggle('primary', !!readMark(l.id));
      b.textContent = readMark(l.id) ? '읽음 ✓ (취소)' : '다 읽음';
      b.classList.toggle('primary', !readMark(l.id));
    }
  };
  window.scrollTo(0, 0);
  return () => boards.forEach((cg) => cg.destroy());
}
