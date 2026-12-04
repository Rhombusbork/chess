import { Chess } from '/vendor/chess.js';
import { Chessground } from '/vendor/chessground.min.js';

const $ = (s) => document.querySelector(s);
const LV = ['패', '무', '승'];
let cg, chess, sid, my;

async function api(path, body) {
  const r = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.status);
  return j;
}

function dests() {
  const d = new Map();
  for (const m of chess.moves({ verbose: true })) {
    if (!d.has(m.from)) d.set(m.from, []);
    if (!d.get(m.from).includes(m.to)) d.get(m.from).push(m.to);
  }
  return d;
}

function sync(movable) {
  const turn = chess.turn() === 'w' ? 'white' : 'black';
  cg.set({ fen: chess.fen(), turnColor: turn, check: chess.inCheck() ? turn : false,
    movable: movable ? { color: turn, dests: dests() } : { color: undefined, dests: new Map() } });
}

function log(san, mine) {
  const li = document.createElement('li');
  li.className = mine ? 'mine' : 'theirs';
  li.innerHTML = '<b></b>';
  li.querySelector('b').textContent = san;
  $('#log').appendChild(li);
  $('#log').scrollTop = 1e9;
}

function status(t, k = '') { $('#status').textContent = t; $('#status').className = 'status ' + k; }

function apply(res) {
  if (res.opp) {
    const m = chess.move({ from: res.opp.slice(0, 2), to: res.opp.slice(2, 4), promotion: res.opp[4] });
    cg.set({ lastMove: [m.from, m.to] });
    log(m.san, false);
  }
  if (res.over) return over(res);
  sync(true);
  status('당신 차례입니다.', 'ask');
}

function over(res) {
  sync(false);
  status(`${res.success ? '성공' : '실패'}: ${res.reason} (최종 판정 ${LV[res.final]})`, res.success ? 'ok' : 'bad');
  const drops = res.drops.map((d) => `<li>${d.ply}수째 <b>${d.move}</b>: ${LV[d.before]} → ${LV[d.after]}${d.better ? ` · 지켰을 수: <b>${d.better}</b>` : ''}</li>`).join('');
  $('#result').innerHTML = `<div class="result ${res.success ? 'ok' : 'bad'}">
    <p class="small">상대: <b>${res.engine}</b> · 레이팅 ${res.R} · 저항 수준 p=${res.p}<br>다음 판 강도: 레이팅 ${res.next.R}, p=${res.next.p}</p>
    <b>결과가 바뀐 수</b>${drops ? `<ol class="small">${drops}</ol>` : '<p class="small">없음. 결과를 끝까지 지켰습니다.</p>'}</div>`;
}

async function start(body) {
  $('#setup').hidden = true;
  $('#play').hidden = false;
  $('#log').innerHTML = '';
  $('#result').innerHTML = '';
  chess = new Chess(body.fen);
  my = body.side;
  $('#title').textContent = body.name || '직접 입력한 포지션';
  cg ||= Chessground($('#board'), { coordinates: true, premovable: { enabled: false }, drawable: { enabled: false },
    movable: { free: false, showDests: true, events: { after: onMove } } });
  cg.set({ orientation: my === 'w' ? 'white' : 'black', lastMove: undefined });
  sync(false);
  status('준비 중… (엔진을 처음 띄우면 몇 초 걸립니다)');
  const res = await api('/api/new', body);
  sid = res.sid;
  $('#meta').textContent = `목표: ${body.goal === 'win' ? '이기기' : `비기기 (${body.hold}수 버티기)`}`;
  apply(res);
}

async function onMove(orig, dest) {
  const piece = chess.get(orig);
  const promo = piece?.type === 'p' && (dest[1] === '8' || dest[1] === '1') ? 'q' : '';
  const m = chess.move({ from: orig, to: dest, promotion: promo || undefined });
  log(m.san, true);
  sync(false);
  status('상대가 생각합니다…');
  try { apply(await api('/api/move', { sid, uci: orig + dest + promo })); }
  catch (e) { status('오류: ' + e.message, 'bad'); }
}

async function init() {
  const sel = $('select[name=pos]');
  let EG = null;
  try { EG = await (await fetch('/data/endgames.json')).json(); } catch { /* 없어도 FEN 입력으로 둘 수 있다 */ }
  sel.innerHTML = EG ? EG.modules.map((m) => `<optgroup label="${m.id} ${m.name}">${m.positions.map((id) => {
    const p = EG.positions[id];
    return `<option value="${id}">${p.name}</option>`;
  }).join('')}</optgroup>`).join('') : '<option value="">(endgames.json 없음)</option>';
  const f = $('#setup');
  const fill = () => {
    const p = EG?.positions[sel.value];
    if (p) { f.side.value = p.side; f.goal.value = p.goal; }
  };
  sel.onchange = fill;
  fill();
  f.onsubmit = (e) => {
    e.preventDefault();
    const p = EG?.positions[sel.value];
    const fen = f.fen.value.trim() || p?.fen;
    if (!fen) return;
    start({ fen, name: f.fen.value.trim() ? '' : p?.name, side: f.side.value, goal: f.goal.value, hold: +f.hold.value || 30 });
  };
  $('#stop').onclick = async () => { if (sid) over(await api('/api/stop', { sid })); };
  $('#again').onclick = () => { $('#play').hidden = true; $('#setup').hidden = false; sid = null; };
}
init();
