// localStorage 읽기/쓰기, 내보내기/가져오기
const KEY = 'chess-trainer-v1';

export const DEFAULT_SETTINGS = {
  newPerDay: 5,     // 하루 새 라인 수
  delay: 400,       // 상대 수 자동 진행 지연 (ms)
  sound: true,
  tryFirst: false,  // 새 라인을 볼 때 보여주기 없이 수부터 둬 보기
  record: false,    // 기록 모드: false면 복습 일정·오답 기록을 저장하지 않는다(연습만)
};

function empty() {
  return {
    version: 1,
    lines: {},      // lineId → { stage, due, introduced, reviews, lapses, last }
    mistakes: {},   // posKey → { count, lineId, ply, last, san }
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
    settings: { ...base.settings, ...(d.settings || {}) },
  };
}

export function save() {
  localStorage.setItem(KEY, JSON.stringify(state));
}

export const store = {
  get lines() { return state.lines; },
  get mistakes() { return state.mistakes; },
  get settings() { return state.settings; },
};

export function setSetting(k, v) {
  state.settings[k] = v;
  save();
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
