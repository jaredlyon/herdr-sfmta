// Where each train lives: its line, half of the strip, and stops. Pure.
// Within each line and half, ranks run out from the station; input order breaks ties.
// Every train faces and runs left to right, so each half reads yard/station, signal, station/yard from the left.
import { SCENE } from "./art.gen.js";

export const YARD_INSET = 4, STATION_GAP = 20, SIGNAL_AT = 0.55, OFFSCREEN = 8;

// Art pixel size in host units, and the whole-art-pixel viewport it exposes.
export function viewport({ width, height }, zoom, displayScale, mode = "auto", pixels = "3") {
  if (mode === "fit") {
    const P = height / SCENE.h;
    return { P, W: Math.floor(width / P), H: SCENE.h };
  }
  const k = mode === "fixed" ? Number(pixels)
    : Math.max(1, Math.floor(height * zoom * displayScale / SCENE.h + 0.02));
  const P = k / (displayScale * zoom);
  return { P, W: Math.floor(width / P), H: Math.floor(height / P) };
}

// placed: [{ address, line, half, rank }] -> Map(address -> { line, half, depth, count })
export function slots(placed) {
  const halves = [[[], []], [[], []], [[], []]];
  for (const a of placed) halves[a.line][a.half].push(a);
  const out = new Map();
  halves.forEach((pair, line) => pair.forEach((list, half) => {
    list.sort((a, b) => a.rank - b.rank);
    list.forEach((a, depth) => out.set(a.address, { line, half, depth, count: list.length }));
  }));
  return out;
}

// Art px available to a train without leaving its block.
export function room(W, slot, tower) {
  return Math.floor(W / 2) / slot.count
    - (slot.depth === 0 ? tower + STATION_GAP : YARD_INSET) - YARD_INSET;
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
