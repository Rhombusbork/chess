// localStorage 읽기/쓰기, 내보내기/가져오기
const KEY = 'chess-trainer-v1';

export const DEFAULT_SETTINGS = {
  newPerDay: 5,     // 하루 새 라인 수
  delay: 400,       // 상대 수 자동 진행 지연 (ms)
  sound: true,
  tryFirst: false,  // 새 라인을 볼 때 보여주기 없이 수부터 둬 보기
  record: false,    // 기록 모드: false면 복습 일정·오답 기록을 저장하지 않는다(연습만)
  egOpp: 'tricky',  // 엔드게임 상대: best | tricky
  egHold: 20,       // 엔드게임 비기기 목표: 이만큼 버티면 성공 (내 수)
  flowCourses: null, // 연속 연습에 넣을 코스 id 목록 (null = 전체)
  flowNew: false,   // 연속 연습에 새 라인도 섞기 (오늘 한도 안에서, 처음엔 보여주기)
  flowQuiet: true,  // 연속 연습에서 주석 숨기기 (수만 연습)
  checkSrc: 'all',  // 수 점검 출처: all | mine | lichess
};

function empty() {
  return {
    version: 1,
    lines: {},      // lineId → { stage, due, introduced, reviews, lapses, last }
    mistakes: {},   // posKey → { count, lineId, ply, last, san }
    endgames: {},   // 엔드게임 포지션 id → { stage, due, introduced, reviews, lapses, last }
    lessons: {},    // 엔드게임 지식 레슨 id → { read }
    checks: {},     // "이 수 둬도 될까?" 문제 id → { seen, wrong, stage, due, ms, last, ok }
    cursor: {},     // 순서대로 학습할 때 마지막 위치: { opening, endgame, lesson } → id, last → 최근 분야
    settings: { ...DEFAULT_SETTINGS },
  };
}

let state = load();

function load() {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return empty();
    return normalize(JSON.parse(raw));
  } catch (e) {
    console.warn('저장 데이터를 읽지 못함, 새로 시작', e);
    return empty();
  }
}

function normalize(d) {
  if (!d || typeof d !== 'object' || typeof d.lines !== 'object') throw new Error('형식이 맞지 않음');
  const base = empty();
  return {
    version: 1,
    lines: d.lines || {},
    mistakes: d.mistakes || {},
    endgames: d.endgames || {},
    lessons: d.lessons || {},
    checks: d.checks || {},
    cursor: d.cursor || {},
    settings: { ...base.settings, ...(d.settings || {}) },
  };
}

export function save() {
  localStorage.setItem(KEY, JSON.stringify(state));
}

export const store = {
  get lines() { return state.lines; },
  get mistakes() { return state.mistakes; },
  get endgames() { return state.endgames; },
  get lessons() { return state.lessons; },
  get checks() { return state.checks; },
  get cursor() { return state.cursor; },
  get settings() { return state.settings; },
};

export function setSetting(k, v) {
  state.settings[k] = v;
  save();
}

/** 순서 학습의 마지막 위치를 기록한다. 내비게이션 정보라 기록 안 함 모드에서도 저장한다. */
export function setCursor(kind, id) {
  state.cursor[kind] = id;
  state.cursor.last = kind === 'opening' ? 'opening' : 'endgame';
  save();
}

/** 가장 최근에 공부한 분야: 'opening' | 'endgame' (레슨도 엔드게임으로 친다) */
export function touchStudy(area) {
  if (state.cursor.last === area) return;
  state.cursor.last = area;
  save();
}
export const lastStudy = () => state.cursor.last || 'opening';

/** 순서 목록에서 cursor 바로 다음부터 한 바퀴 돌며 ok를 만족하는 id들 (cursor 없으면 처음부터) */
export function fromCursor(ids, kind, ok = () => true) {
  const at = ids.indexOf(state.cursor[kind]);
  const order = at < 0 ? ids : [...ids.slice(at + 1), ...ids.slice(0, at + 1)];
  return order.filter(ok);
}

/**
 * 지금 데이터에 없는 라인의 기록을 지운다. 라인 id는 수순의 해시라서
 * 레퍼토리에서 수순이 바뀌거나 빠진 라인의 옛 기록이 여기서 정리된다.
 * 데이터를 정상적으로 읽었을 때만 부른다(빈 데이터로 전부 지우지 않도록).
 */
export function pruneLines(validIds) {
  const ok = new Set(validIds);
  if (!ok.size) return 0;
  let n = 0;
  for (const id of Object.keys(state.lines)) if (!ok.has(id)) { delete state.lines[id]; n++; }
  for (const [k, m] of Object.entries(state.mistakes)) if (!ok.has(m.lineId)) { delete state.mistakes[k]; n++; }
  if (state.cursor.opening && !ok.has(state.cursor.opening)) { delete state.cursor.opening; n++; }
  if (n) save();
  return n;
}

export function exportJSON() {
  const blob = new Blob([JSON.stringify(state, null, 1)], { type: 'application/json' });
  const a = document.createElement('a');
  const d = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  a.href = URL.createObjectURL(blob);
  a.download = `chess-trainer-${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export async function importJSON(file) {
  const text = await file.text();
  state = normalize(JSON.parse(text)); // 형식이 틀리면 throw
  save();
}

export function resetAll() {
  state = empty();
  save();
}
