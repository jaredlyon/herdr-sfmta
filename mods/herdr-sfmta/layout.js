// Where each train lives: its line, which half of the strip, and its stops. Pure.
// Lines are tabs in order; a tab's first agent owns the west half, the second the east half (mirrored).

export const YARD_INSET = 4, STATION_GAP = 14, SIGNAL_AT = 0.55, OFFSCREEN = 8;

// agents: [{ address, tab }] in agents() order -> Map(address -> { line, half, depth, count })
export function slots(agents) {
  const rank = new Map();
  const byLine = [[], [], []];
  for (const a of agents) {
    if (!rank.has(a.tab)) rank.set(a.tab, rank.size);
    byLine[Math.min(rank.get(a.tab), 2)].push(a.address); // a 4th agent tab shares the subway
  }
  const out = new Map();
  byLine.forEach((list, line) => {
    const count = [Math.ceil(list.length / 2), Math.floor(list.length / 2)];
    list.forEach((address, j) => out.set(address, { line, half: j % 2, depth: Math.floor(j / 2), count: count[j % 2] }));
  });
  return out;
}

// Train-left x for each stop of a train `len` wide in `slot`, on a strip `W` wide; `tower` = SCENE.center.tower.
export function stops(W, slot, len, tower) {
  const { half, depth, count } = slot;
  const blockW = Math.floor(W / 2) / count;
  const a = (count - 1 - depth) * blockW; // depth 0 is the block next to the station
  const b = a + blockW;
  const yard = Math.round(a + YARD_INSET);
  const station = Math.round(b - (depth === 0 ? tower + STATION_GAP : YARD_INSET) - len);
  const mast = Math.round(a + blockW * SIGNAL_AT);
  const signal = Math.max(yard, mast - 2 - len);
  if (half === 0) return { yard, signal, station, mast, off: -len - OFFSCREEN };
  const m = (x) => W - x - len;
  return { yard: m(yard), signal: m(signal), station: m(station), mast: W - mast - 1, off: W + OFFSCREEN };
}
