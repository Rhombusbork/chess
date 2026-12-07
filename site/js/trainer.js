// 한 라인 연습 루프 (trainer_plan.md 4-1)
import { Chess } from '../vendor/chess.js';
import { Chessground } from '../vendor/chessground.min.js';
import { store } from './storage.js';
import { recordMistake } from './srs.js';

const COLOR = { w: 'white', b: 'black' };
export const posKey = (fen) => fen.split(' ').slice(0, 4).join(' ');
const matches = (uci, orig, dest) => orig === uci.slice(0, 2) && dest === uci.slice(2, 4);
// 주석 뒤에 대안 정답을 붙인다
const withAlts = (m) => {
  if (!m.alts?.length) return m.comment || '';
  const dots = m.num.endsWith('...') ? '…' : '';
  const alt = `(대안 정답: ${m.alts.map((a) => dots + a.san).join(', ')})`;
  return m.comment ? `${m.comment} ${alt}` : alt;
};

const uciMove = (u) => (u.length > 4 ? { from: u.slice(0, 2), to: u.slice(2, 4), promotion: u[4] } : { from: u.slice(0, 2), to: u.slice(2, 4) });

function destsOf(chess) {
  const dests = new Map();
  for (const m of chess.moves({ verbose: true })) {
    if (!dests.has(m.from)) dests.set(m.from, []);
    dests.get(m.from).push(m.to);
  }
  return dests;
}

// ── 소리 (외부 파일 없이 WebAudio로) ──
let audio;
function beep(kind) {
  if (!store.settings.sound) return;
  try {
    audio ||= new (window.AudioContext || window.webkitAudioContext)();
    const tones = { move: [[660, 0.05]], wrong: [[200, 0.12], [150, 0.15]], done: [[523, 0.1], [659, 0.1], [784, 0.18]] }[kind];
    let t = audio.currentTime;
    for (const [f, d] of tones) {
      const o = audio.createOscillator(), g = audio.createGain();
      o.type = kind === 'wrong' ? 'square' : 'sine';
      o.frequency.value = f;
      g.gain.setValueAtTime(0.08, t);
      g.gain.exponentialRampToValueAtTime(0.001, t + d);
      o.connect(g).connect(audio.destination);
      o.start(t);
      o.stop(t + d);
      t += d * 0.9;
    }
  } catch { /* 소리는 실패해도 무시 */ }
}

/**
 * el: { board, comment, log, progress, status, controls }
 * 콜백: onFinish({ mistakes, perfect, line }), onShowDone()
 */
export class LineTrainer {
  constructor(el, { onFinish, onShowDone } = {}) {
    this.el = el;
    this.onFinish = onFinish;
    this.onShowDone = onShowDone;
    this.cg = Chessground(el.board, {
      coordinates: true,
      animation: { enabled: true, duration: 200 },
      premovable: { enabled: false },
      drawable: { enabled: false },
      highlight: { lastMove: true, check: true },
      movable: { free: false, showDests: true, events: { after: (o, d) => this.userMove(o, d) } },
    });
    this.timer = null;
    this.token = 0; // 라인이 바뀌면 이전 타이머를 무효화
  }

  destroy() {
    clearTimeout(this.timer);
    this.token++;
    this.cg.destroy();
  }

  /** mode: 'test' | 'show', startPly: 이 수까지는 바로 진행 */
  load(line, { mode = 'test', startPly = 0, quiet = false } = {}) {
    clearTimeout(this.timer);
    this.token++;
    this.line = line;
    this.mode = mode;
    this.quiet = quiet && mode === 'test'; // 주석 숨기기: 수만 연습 (보여주기 모드에서는 항상 주석)
    this.my = line.color;
    this.chess = new Chess();
    this.idx = 0;
    this.played = new Set(); // 이미 둔 내 수의 ply 인덱스 (수순 바꾸기 때문에 idx와 다를 수 있다)
    this.lastUci = null;
    this.note = null;
    this.mistakes = 0;
    this.plyMistakes = 0;
    this.finished = false;
    this.busy = false; // 대안 정답을 메인 수로 바꾸는 동안 입력을 막는다
    this.el.log.innerHTML = '';
    this.el.log.classList.toggle('quiet', this.quiet);
    this.setComment('', '');
    this.cg.set({
      orientation: COLOR[this.my],
      fen: this.chess.fen(),
      lastMove: undefined,
      check: false,
      movable: { color: undefined, dests: new Map() },
      drawable: { autoShapes: [] },
      highlight: { custom: new Map() },
    });
    for (let i = 0; i < startPly && i < line.moves.length; i++) this.apply(line.moves[i], false);
    this.sync();
    if (mode === 'show') {
      this.renderShowControls();
      this.updateProgress();
    } else {
      this.renderTestControls();
      this.step();
    }
  }

  // ── 공통 ──
  /** m: 라인의 수. 수순을 바꿔 둔 경우에도 그 수의 주석을 쓰고, 수 번호·SAN은 실제 보드 기준 */
  apply(m, show = true) {
    const num = `${this.chess.fen().split(' ')[5]}${this.chess.turn() === 'w' ? '.' : '...'}`;
    const res = this.chess.move(uciMove(m.uci));
    const shown = res.san === m.san && num === m.num ? m : { ...m, san: res.san, num };
    if (m.mine) this.played.add(this.line.moves.indexOf(m));
    this.idx++;
    this.lastUci = m.uci;
    this.lastShown = shown;
    this.logMove(shown);
    if (show) this.setComment(shown.num + shown.san, this.quiet ? '' : withAlts(shown));
  }

  /** 연습 중에 주석 숨기기를 켜고 끈다. 켜면 지금까지의 주석도 기록에서 감춘다 */
  setQuiet(q) {
    this.quiet = q && this.mode === 'test';
    this.el.log.classList.toggle('quiet', this.quiet);
    if (!this.quiet && this.idx > 0 && !this.finished && this.lastShown) {
      this.el.comment.querySelector('.c-body').textContent = withAlts(this.lastShown) || '—';
    }
  }

  /** 지금까지 둔 내 수가 메인 라인 순서 그대로인가 */
  onMain() {
    for (let i = 0; i < this.idx; i++) if (this.line.moves[i].mine && !this.played.has(i)) return false;
    return true;
  }

  /** 지금 포지션에서 정답으로 받는 내 수들 (라인의 ply 인덱스). 첫 번째가 화살표로 보여 줄 수 */
  accepted() {
    const flex = this.line.flex?.[posKey(this.chess.fen())];
    if (this.onMain()) {
      const rest = (flex || []).filter((p) => p !== this.idx);
      return [this.idx, ...rest];
    }
    return (flex || []).filter((p) => !this.played.has(p));
  }

  sync(movable = false) {
    const last = this.idx > 0 ? this.lastUci : null;
    const turn = COLOR[this.chess.turn()];
    this.cg.set({
      fen: this.chess.fen(),
      turnColor: turn,
      lastMove: last ? [last.slice(0, 2), last.slice(2, 4)] : undefined,
      check: this.chess.inCheck() ? turn : false,
      movable: movable ? { color: turn, dests: destsOf(this.chess) } : { color: undefined, dests: new Map() },
    });
    this.updateProgress();
  }

  setComment(head, text) {
    this.el.comment.querySelector('.c-head').textContent = head;
    this.el.comment.querySelector('.c-body').textContent = text || (head && !this.quiet ? '—' : '');
    this.el.comment.classList.remove('final');
  }

  logMove(m) {
    const li = document.createElement('li');
    li.className = m.mine ? 'mine' : 'theirs';
    li.innerHTML = `<b></b> <span></span>`;
    li.querySelector('b').textContent = m.num + m.san;
    li.querySelector('span').textContent = withAlts(m);
    this.el.log.appendChild(li);
    this.el.log.scrollTop = this.el.log.scrollHeight; // 페이지 전체는 스크롤하지 않는다
  }

  updateProgress() {
    const mine = this.line.moves.filter((m) => m.mine).length;
    const done = this.line.moves.slice(0, this.idx).filter((m) => m.mine).length;
    this.el.progress.textContent = `${done} / ${mine}수`;
    this.el.progress.style.setProperty('--p', mine ? done / mine : 0);
  }

  status(text, kind = '') {
    this.el.status.textContent = text;
    this.el.status.className = 'status ' + kind;
  }

  // ── 학습(보여주기) 모드 ──
  renderShowControls() {
    const c = this.el.controls;
    c.innerHTML = `
      <button class="btn" data-a="prev" aria-label="이전 수" title="이전 수 (←)">←</button>
      <button class="btn primary" data-a="next" aria-label="다음 수" title="다음 수 (→ / Space)">다음 수 →</button>
      <button class="btn" data-a="try" title="보지 않고 바로 수를 둬 본다">바로 둬 보기</button>`;
    c.onclick = (e) => {
      const b = e.target.closest('button');
      b?.blur(); // 스페이스바가 포커스된 버튼을 다시 누르지 않게
      const a = b?.dataset.a;
      if (a === 'next') this.showNext();
      if (a === 'prev') this.showPrev();
      if (a === 'try') this.onShowDone?.();
    };
    this.status('수와 주석을 읽으며 넘겨 보세요 (→ / Space, ←). 끝까지 보면 바로 테스트합니다.');
    this.updateShowButtons();
  }

  /** 키보드: 보여주기 모드에서 → / Space = 다음, ← = 이전. 처리했으면 true */
  key(k) {
    if (this.mode !== 'show') return false;
    if (k === 'ArrowRight' || k === ' ') { this.showNext(); return true; }
    if (k === 'ArrowLeft') { this.showPrev(); return true; }
    return false;
  }

  showNext() {
    if (this.idx >= this.line.moves.length) return this.onShowDone?.();
    this.apply(this.line.moves[this.idx]);
    beep('move');
    this.sync();
    if (this.idx === this.line.moves.length) this.showFinal();
    this.updateShowButtons();
  }

  showPrev() {
    if (this.idx === 0) return;
    const target = this.idx - 1;
    this.chess = new Chess();
    this.idx = 0;
    this.played = new Set();
    this.el.log.innerHTML = '';
    for (let i = 0; i < target; i++) this.apply(this.line.moves[i], false);
    const m = this.line.moves[target - 1];
    m ? this.setComment(m.num + m.san, withAlts(m)) : this.setComment('', '');
    this.sync();
    this.updateShowButtons();
  }

  updateShowButtons() {
    const c = this.el.controls, end = this.idx >= this.line.moves.length;
    c.querySelector('[data-a=prev]').disabled = this.idx === 0;
    const next = c.querySelector('[data-a=next]');
    next.textContent = end ? '테스트 시작 →' : '다음 수 →';
    c.querySelector('[data-a=try]').hidden = end;
  }

  // ── 테스트 모드 ──
  renderTestControls() {
    const c = this.el.controls;
    c.innerHTML = `<button class="btn" data-a="hint">모르겠음 (정답 보기)</button>`;
    c.onclick = (e) => {
      if (e.target.closest('button')?.dataset.a === 'hint') this.giveUp();
    };
  }

  step() {
    if (this.idx >= this.line.moves.length) return this.finish();
    const m = this.line.moves[this.idx];
    const myTurn = this.chess.turn() === this.my;
    if (myTurn) {
      this.plyMistakes = 0;
      this.sync(true);
      this.status(this.note ? `${this.note} 당신 차례입니다.` : '당신 차례입니다.', 'ask');
      this.note = null;
      return;
    }
    this.sync(false);
    this.status(this.note || '상대가 둡니다…', this.note ? 'ok' : '');
    const tok = this.token;
    this.timer = setTimeout(() => {
      if (tok !== this.token) return;
      this.apply(m);
      beep('move');
      this.step();
    }, store.settings.delay);
  }

  userMove(orig, dest) {
    if (this.mode !== 'test' || this.finished || this.busy) return;
    const acc = this.accepted();
    if (!acc.length) return;
    const main = this.onMain();
    const m = this.line.moves[acc[0]]; // 오답일 때 보여 줄 수
    const hit = acc.find((p) => matches(this.line.moves[p].uci, orig, dest));
    if (hit !== undefined) {
      const hm = this.line.moves[hit];
      this.cg.setAutoShapes([]);
      this.cg.set({ highlight: { custom: new Map() } });
      this.apply(hm);
      beep('move');
      this.status(this.plyMistakes ? '맞았습니다. (오답 있었음)' : '정답!', 'ok');
      if (hit !== acc[0] && main) {
        const dots = m.num.endsWith('...') ? '…' : '';
        this.note = `수순 바꾸기 OK (메인 라인은 ${dots}${m.san} 먼저, 같은 포지션으로 이어짐).`;
      }
      this.step();
      return;
    }
    const alt = main ? m.alts?.find((a) => matches(a.uci, orig, dest)) : undefined;
    if (alt) {
      // 대안 정답: 맞은 것으로 치고, 잠깐 보여 준 뒤 메인 수로 바꿔 라인을 이어간다
      this.busy = true;
      this.cg.setAutoShapes([{ orig: m.uci.slice(0, 2), dest: m.uci.slice(2, 4), brush: 'blue' }]);
      this.cg.set({ movable: { color: undefined, dests: new Map() } });
      beep('move');
      const dots = m.num.endsWith('...') ? '…' : '';
      this.status(`좋은 수! ${dots}${alt.san}도 정답입니다. 이 라인은 ${dots}${m.san}로 이어갑니다.`, 'ok');
      const tok = this.token;
      this.timer = setTimeout(() => {
        if (tok !== this.token) return;
        this.busy = false;
        this.cg.setAutoShapes([]);
        this.cg.set({ highlight: { custom: new Map() } });
        this.apply(m);
        this.step();
      }, 1800);
      return;
    }
    // 오답: 기록하고 되돌린다
    this.mistakes++;
    this.plyMistakes++;
    recordMistake(posKey(this.chess.fen()), this.line._id, this.idx, m.san);
    beep('wrong');
    this.cg.set({ highlight: { custom: new Map([[dest, 'wrong']]) } });
    const wrap = this.el.board;
    wrap.classList.remove('shake');
    void wrap.offsetWidth;
    wrap.classList.add('shake');
    const tok = this.token;
    setTimeout(() => {
      if (tok !== this.token) return;
      this.sync(true);
      this.cg.set({ highlight: { custom: new Map() } });
      if (this.plyMistakes >= 2) this.showArrow(m);
    }, 350);
    this.status(this.plyMistakes >= 2 ? '정답을 화살표로 보여줍니다. 직접 두세요.' : '틀렸습니다. 다시 생각해 보세요: 이 포지션의 계획은?', 'bad');
  }

  showArrow(m) {
    this.cg.setAutoShapes([{ orig: m.uci.slice(0, 2), dest: m.uci.slice(2, 4), brush: 'green' }]);
  }

  giveUp() {
    if (this.finished || this.busy || this.chess.turn() !== this.my) return;
    const m = this.line.moves[this.accepted()[0]];
    if (!m) return;
    if (this.plyMistakes < 2) {
      this.mistakes++;
      this.plyMistakes = 2;
      recordMistake(posKey(this.chess.fen()), this.line._id, this.idx, m.san);
    }
    this.showArrow(m);
    this.status('정답을 화살표로 보여줍니다. 직접 두세요.', 'bad');
  }

  finish() {
    this.finished = true;
    this.sync(false);
    this.showFinal();
    const perfect = this.mistakes === 0;
    beep('done');
    this.status(perfect ? '완벽! 라인을 끝냈습니다.' : `라인 끝. 오답 ${this.mistakes}개.`, perfect ? 'ok' : 'bad');
    this.el.controls.innerHTML = '';
    this.onFinish?.({ mistakes: this.mistakes, perfect, line: this.line });
  }

  showFinal() {
    const last = this.line.moves[this.line.moves.length - 1];
    this.el.comment.querySelector('.c-head').textContent = '이 구조의 계획';
    this.el.comment.querySelector('.c-body').textContent = last.comment || '—';
    this.el.comment.classList.add('final');
  }
}
