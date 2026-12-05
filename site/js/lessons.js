// 엔드게임 지식 레슨 (data/lessons.json, 원본 endgames/lessons/*.md)
// 책에서 배우는 원리 + 테이블베이스로 검증한 예시 보드 + 엔드게임 트레이너 연습 포지션
import { Chessground } from '../vendor/chessground.min.js';
import { store, save } from './storage.js';

const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const GOAL_TEXT = { win: '이기기', draw: '비기기' };

function readMark(id) {
  return store.lessons[id]?.read;
}

export function renderLessonHome(app, L) {
  const groups = [];
  for (const l of L.lessons) {
    let g = groups.find((x) => x.name === l.group);
    if (!g) groups.push((g = { name: l.group, items: [] }));
    g.items.push(l);
  }
  const done = L.lessons.filter((l) => readMark(l.id)).length;
  app.onclick = null;
  app.innerHTML = `
    <h2>엔드게임 지식</h2>
    <p class="muted small">책(Shereshevsky, Carlsen·Howell 『Grind Like a Grandmaster』, Smerdon 『Complete Chess Swindler』, Silman, de la Villa)에서 배우는 원리를 정리했습니다.
      예시 수순은 모두 테이블베이스로 검증했고, 각 레슨 끝의 연습 포지션은 엔드게임 트레이너에서 바로 둘 수 있습니다.</p>
    <p class="small">읽은 레슨 ${done} / ${L.lessons.length}</p>
    ${groups.map((g) => `
      <section class="lesson-group">
        <h3>${esc(g.name)}</h3>
        <div class="lesson-list">${g.items.map((l) => `
          <a class="lesson-card${readMark(l.id) ? ' read' : ''}" href="#/learn/${esc(l.id)}">
            <div class="row"><b>${esc(l.id)} · ${esc(l.title)}</b>${readMark(l.id) ? '<span class="small muted">읽음 ✓</span>' : ''}</div>
            <div class="small muted">${esc(l.rule)}</div>
          </a>`).join('')}</div>
      </section>`).join('')}
    <p class="muted small foot">데이터 빌드: ${esc(L.generated)}</p>`;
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
  const practiceIds = l.blocks.filter((b) => b.type === 'practice').map((b) => b.id);
  app.onclick = null;
  app.innerHTML = `
    <article class="lesson">
      <p class="small"><a href="#/learn">← 엔드게임 지식</a> · <span class="muted">${esc(l.group)}</span></p>
      <h2>${esc(l.id)} · ${esc(l.title)}</h2>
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
      ${l.sources.length ? `<div class="sources small muted"><b>출처</b><ul>${l.sources.map((s) => `<li>${esc(s)}</li>`).join('')}</ul></div>` : ''}
      <div class="row gap lesson-nav">
        ${prev ? `<a class="btn" href="#/learn/${esc(prev.id)}">← ${esc(prev.id)}</a>` : '<span></span>'}
        <button class="btn${readMark(l.id) ? '' : ' primary'}" data-a="read">${readMark(l.id) ? '읽음 ✓ (취소)' : '다 읽음'}</button>
        ${practiceIds.length > 1 ? `<button class="btn" data-a="all">연습 ${practiceIds.length}개 모두</button>` : ''}
        ${next ? `<a class="btn" href="#/learn/${esc(next.id)}">${esc(next.id)} →</a>` : '<span></span>'}
      </div>
    </article>`;
  const boards = [];
  app.querySelectorAll('.lesson-board').forEach((el) => boards.push(mountBoard(el, l.blocks[+el.dataset.b])));
  app.onclick = (e) => {
    const b = e.target.closest('button');
    if (!b || b.closest('.lesson-board')) return;
    if (b.dataset.practice) startEndgame([b.dataset.practice]);
    if (b.dataset.a === 'all') startEndgame(practiceIds.filter((p) => EG?.positions[p]));
    if (b.dataset.a === 'read') {
      if (readMark(l.id)) delete store.lessons[l.id];
      else store.lessons[l.id] = { read: Date.now() };
      save();
      b.textContent = readMark(l.id) ? '읽음 ✓ (취소)' : '다 읽음';
      b.classList.toggle('primary', !readMark(l.id));
    }
  };
  window.scrollTo(0, 0);
  return () => boards.forEach((cg) => cg.destroy());
}
