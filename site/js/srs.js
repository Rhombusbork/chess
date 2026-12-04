// 라이트너 방식 간격 반복 (라인 단위)
import { store, save } from './storage.js';

const H = 3600e3, D = 24 * H;
// 단계 1~7의 다음 복습까지 간격
export const INTERVALS = [4 * H, 1 * D, 3 * D, 7 * D, 14 * D, 30 * D, 90 * D];
export const MAX_STAGE = INTERVALS.length;
export const STAGE_LABELS = ['4시간', '1일', '3일', '1주', '2주', '1개월', '3개월'];

export const rec = (id) => store.lines[id];
/** 기록 모드인가. 꺼져 있으면 아래 저장 함수들은 아무것도 바꾸지 않는다. */
export const recording = () => !!store.settings.record;
export const isNew = (id) => !store.lines[id];
export const isDue = (id, now = Date.now()) => !!store.lines[id] && store.lines[id].due <= now;

function startOfToday() {
  const d = new Date();
  d.setHours(0, 0, 0, 0);
  return d.getTime();
}

export function introducedToday() {
  const t = startOfToday();
  return Object.values(store.lines).filter((r) => r.introduced >= t).length;
}

export function newQuota() {
  return Math.max(0, store.settings.newPerDay - introducedToday());
}

// 새 라인을 학습하고 테스트까지 마쳤을 때: 결과와 상관없이 1단계(4시간)
export function introduce(id) {
  if (!recording()) return;
  const now = Date.now();
  store.lines[id] = { stage: 1, due: now + INTERVALS[0], introduced: now, reviews: 0, lapses: 0, last: now };
  save();
}

// 복습 결과 반영: 완벽 → 다음 단계, 하나라도 틀림 → 1단계
export function grade(id, perfect) {
  if (!recording()) return;
  const now = Date.now();
  const r = store.lines[id];
  if (!r) return introduce(id);
  r.reviews++;
  r.last = now;
  if (perfect) r.stage = Math.min(r.stage + 1, MAX_STAGE);
  else { r.stage = 1; r.lapses++; }
  r.due = now + INTERVALS[r.stage - 1];
  save();
}

export function recordMistake(posKey, lineId, ply, expectedSan) {
  if (!recording()) return;
  const m = store.mistakes[posKey] || { count: 0 };
  m.count++;
  m.lineId = lineId;
  m.ply = ply;
  m.san = expectedSan;
  m.last = Date.now();
  store.mistakes[posKey] = m;
  save();
}

export function topMistakes(lines, n = 10) {
  return Object.entries(store.mistakes)
    .filter(([, m]) => lines[m.lineId])
    .sort((a, b) => b[1].count - a[1].count || b[1].last - a[1].last)
    .slice(0, n)
    .map(([key, m]) => ({ key, ...m }));
}

export function clearMistake(posKey) {
  if (!recording()) return;
  delete store.mistakes[posKey];
  save();
}

export function relTime(ts, now = Date.now()) {
  const d = ts - now;
  if (d <= 0) return '지금';
  if (d < H) return `${Math.ceil(d / 60e3)}분 후`;
  if (d < D) return `${Math.round(d / H)}시간 후`;
  return `${Math.round(d / D)}일 후`;
}
