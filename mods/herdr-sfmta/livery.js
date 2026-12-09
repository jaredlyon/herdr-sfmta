import { SCENE } from "./art.gen.js";

export const hash = (s) => { // 32-bit FNV-1a
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 0x01000193);
  return h >>> 0;
};

const liveries = SCENE.liveries ?? {};
const totals = {};
export const LIVERIES = new Map();
for (const [kind, list] of Object.entries(liveries)) {
  const line = SCENE.trains.findIndex((halves) => halves.includes(kind));
  const half = SCENE.trains[line].indexOf(kind);
  totals[kind] = list.reduce((sum, livery) => sum + livery.weight, 0);
  for (const { name, sheet } of list) LIVERIES.set(name, { kind, line, half, sheet });
}

export function liveryFor(kind, seed, pinned = null) {
  const list = liveries[kind];
  if (!list?.length) return null;
  const pin = LIVERIES.get(pinned);
  if (pin?.kind === kind) return { name: pinned, sheet: pin.sheet };
  let r = hash(seed + ":livery") % totals[kind];
  for (const { name, sheet, weight } of list) {
    if (r < weight) return { name, sheet };
    r -= weight;
  }
}

export function carSheets(kind, sheet, seed, n) {
  if (n === 0) return [];
  const list = liveries[kind];
  let sheets;
  if (kind === "fline" && list?.length) {
    sheets = list.filter((livery) => livery.pcc && livery.sheet !== sheet)
      .map((livery) => ({ sheet: livery.sheet, rank: hash(seed + ":" + livery.name) }))
      .sort((a, b) => a.rank - b.rank).map((livery) => livery.sheet);
  } else if (kind === "cablecar" && list?.length) {
    sheets = [(list.find((livery) => livery.sheet === sheet) ?? list.find((livery) => livery.name === "powell")).trailer];
  } else {
    const car = list?.find((livery) => livery.sheet === sheet)?.car;
    sheets = car ? [car] : SCENE.cars[kind]?.sheets;
  }
  return sheets?.length ? Array.from({ length: n }, (_, k) => sheets[k % sheets.length]) : [];
}
