// Where each train lives: its line, which half of the strip, and its stops. Pure.
// Lines are tabs in order (or `line` when given: tab 1 elevated, 2 street, 3 subway); a tab's even panes
// (left first) own the west half, odd panes the east half, so a train keeps its half when its neighbour changes.
// Every train faces and runs left to right, so each half reads yard/station, signal, station/yard from the left.

export const YARD_INSET = 4, STATION_GAP = 20, SIGNAL_AT = 0.55, OFFSCREEN = 8;

// agents: [{ address, tab, line?, seat? }] in display order; line = 0..2; seat = the pane's index among its tab's
// terminal panes (default: the agent's index in its tab) -> Map(address -> { line, half, depth, count })
export function slots(agents) {
  const rank = new Map(), seen = new Map();
  const halves = [[[], []], [[], []], [[], []]];
  for (const a of agents) {
    if (!rank.has(a.tab)) rank.set(a.tab, rank.size);
    const k = seen.get(a.tab) ?? 0;
    seen.set(a.tab, k + 1);
    halves[Math.min(a.line ?? rank.get(a.tab), 2)][(a.seat ?? k) % 2].push(a.address); // a 4th agent tab shares the subway
  }
  const out = new Map();
  halves.forEach((pair, line) => pair.forEach((list, half) =>
    list.forEach((address, depth) => out.set(address, { line, half, depth, count: list.length }))));
  return out;
}

// Train-left x for each stop of a train `len` wide in `slot`, on a strip `W` wide; `tower` = SCENE.center.tower.
// `mast` is the signal's column (the train stops with its nose just short of it); `enter` and `exit` are off screen.
export function stops(W, slot, len, tower) {
  const { half, depth, count } = slot;
  const blockW = Math.floor(W / 2) / count;
  const a = (count - 1 - depth) * blockW; // depth 0 is the block next to the station
  const b = a + blockW;
  const mastW = Math.round(a + blockW * SIGNAL_AT);
  const inner = depth === 0 ? tower + STATION_GAP : YARD_INSET;
  const ends = { enter: -len - OFFSCREEN, exit: W + OFFSCREEN };
  if (half === 0) {
    const yard = Math.round(a + YARD_INSET);
    return { yard, signal: Math.max(yard, mastW - 2 - len), station: Math.round(b - inner - len), mast: mastW, ...ends };
  }
  const station = Math.round(W - b + inner), mast = W - mastW - 1;
  return { yard: Math.round(W - a - YARD_INSET - len), signal: Math.max(station, mast - 2 - len), station, mast, ...ends };
}
