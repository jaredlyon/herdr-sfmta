// Decides where every train is and what the station shows. Pure: step() is called on every render
// with Herdr's agents and returns a view plus `nextWake`, the next time the scene changes by itself.
// Every train runs left to right only. A working train crosses the strip, waits off screen and comes
// in again from the left; a train whose stop is behind it goes round the same way without waiting.
import { slots, stops, room } from "./layout.js";
import { SPRITES, SCENE } from "./art.gen.js";
import { hash, liveryFor, carSheets } from "./livery.js";

export const SPEED = { "bart-classic": 220, "bart-new": 220, "muni-red": 180, "muni-orange": 180, fline: 150, cablecar: 110 }; // art px per second, by train kind
export const GAP = [10_000, 20_000];                     // ms a working train stays off screen between passes
export const RAMP = 60;                                  // art px a train takes to reach full speed from a stop, and to brake to one
export const STEP_MS = 60;                               // launches and brakes are linear steps this long, each a little faster or slower
export const ENTRY_CLEAR = 0.3;                          // a train comes in only when every rolling train on its line is past this fraction of the strip
export const HOLD_POLL = 250;                            // ms between checks while a train waits off screen for the line to clear
export const PARTY = { count: 3, window: 300_000, length: 60_000, cooldown: 1_800_000 };
export const MAX_CARS = 4;
const clean = (s) => (s ?? "").replace(/^(?:\[ [!.] \] |[✋⏳]\uFE0F?(?=\s)|(?!(?:\p{Emoji}\uFE0F|[#*]\u20E3))[^\p{L}\p{N}\p{Ps}\p{Pi}\p{Emoji_Presentation}])+/u, "").trim();
export const trainName = (a) => {
  const session = /^π(.*?\p{L}.*?)(?::\s|$)/u.exec(a.title || "")?.[1].replace(/[^\p{L}\p{N} _.-]/gu, "").trim();
  const live = clean(a.title);
  const path = /^[~/]|^[A-Za-z]:\\/.test((a.title ?? "").replace(/^[^\p{L}\p{N}~/]+/u, ""));
  const telling = live && live !== a.address && live !== a.programName && !path && !live.includes("@") && live.toLowerCase() !== a.programKey;
  return session || a.paneName || (a.tabNamed && a.tabName) || (telling && live) || a.programName || a.app || a.tabName || "";
};
export const wait = (ms) => (ms < 3_600_000 ? `${Math.floor(ms / 60_000)}m` : `${Math.floor(ms / 3_600_000)}h`);
// Every move is a linear leg, so this is exactly where the native transition has the train.
export const posAt = (t, now) => {
  const { from, to, t0, dur } = t.seg;
  return dur ? from + (to - from) * Math.min(1, Math.max(0, (now - t0) / dur)) : to;
};
const speedAt = (t, now) => (now < t.seg.t0 + t.seg.dur ? ((t.seg.to - t.seg.from) / t.seg.dur) * 1000 : 0); // art px per second

export const gapMs = (address, lap, [lo, hi] = GAP) => lo + (hash(`${address}:${lap}`) % (hi - lo + 1));

// Constant acceleration `acc` (art px/s²) from speed u to w, as [art px, speed] steps of equal time. Each step runs at
// the average speed of its slice, so it ends exactly where the smooth curve would be.
function ramp(u, w, acc) {
  const T = Math.abs(w - u) / acc, n = Math.max(1, Math.round((T * 1000) / STEP_MS));
  return Array.from({ length: n }, (_, k) => {
    const s = u + ((w - u) * (k + 0.5)) / n;
    return [(s * T) / n, s];
  });
}

// The legs of a run from x0 to x1, starting at speed u with full speed v (art px/s): constant acceleration up to v,
// or as fast as a short hop allows, a cruise, and constant braking to a standstill when the run ends at a stop.
// A train already too fast to stop in time at the usual rate brakes harder.
export function legs(x0, x1, v, u, stop) {
  const dist = x1 - x0;
  if (!(dist > 0)) return [];
  const acc = (v * v) / (2 * RAMP), d = (a, b) => Math.abs(b * b - a * a) / (2 * acc);
  let steps;
  if (!stop) steps = d(u, v) < dist ? [...ramp(u, v, acc), [dist - d(u, v), v]] : ramp(u, Math.sqrt(u * u + 2 * acc * dist), acc);
  else if (d(u, 0) >= dist) steps = ramp(u, 0, (u * u) / (2 * dist));
  else {
    const peak = Math.min(v, Math.sqrt(acc * dist + (u * u) / 2));
    steps = [...ramp(u, peak, acc), ...(peak === v ? [[dist - d(u, v) - d(v, 0), v]] : []), ...ramp(peak, 0, acc)];
  }
  let x = x0;
  const out = steps.filter(([px]) => px > 1e-6).map(([px, s]) => ({ to: (x += px), dur: Math.max(1, Math.round((px / s) * 1000)) }));
  out[out.length - 1].to = x1;
  return out;
}

const rolling = (t, now) => now < t.seg.t0 + t.seg.dur || t.queue.length > 0;
const cut = (s, n) => (s ?? "").slice(0, n);
const ACTIVE = ["working", "blocked", "done"];
const stopFor = (st, status) => (status === "blocked" ? st.signal : status === "done" ? st.station : st.yard);

function place(t, x, now) {
  t.seg = { from: x, to: x, t0: now, dur: 0 };
  t.queue = [];
  t.target = null;
}

// Head for x from wherever the train is now, keeping its current speed.
function run(t, x, stop, now, u = speedAt(t, now)) {
  const pos = posAt(t, now);
  t.queue = legs(pos, x, t.v, u, stop);
  if (!t.queue.length) return place(t, x, now);
  const leg = t.queue.shift();
  t.seg = { from: pos, to: leg.to, t0: now, dur: leg.dur };
  t.target = x;
}

const lineClear = (w, t, now, W) =>
  ![...w.trains.values()].some((o) => o !== t && o.slot.line === t.slot.line && rolling(o, now) && posAt(o, now) < ENTRY_CLEAR * W);

export function createWorld({ gap = GAP } = {}) {
  return { trains: new Map(), first: true, width: null, dones: [], party: null, partyReadyAt: 0, gap };
}

const carWidth = (sheets, k) => SPRITES[`${sheets[k]}.lit`].w;
const lengthOf = (sheet, sheets, gap, n) => {
  let len = SPRITES[`${sheet}.lit`].w;
  for (let k = 0; k < n; k++) len += gap + carWidth(sheets, k);
  return len;
};
const partsOf = (t) => {
  const base = SPRITES[`${t.sheet}.lit`].w;
  let x = t.len - base;
  const parts = [{ sheet: t.sheet, x, w: base }];
  for (let k = 0; k < t.cars; k++) {
    const w = carWidth(t.sheets, k);
    x -= t.gap + w;
    parts.push({ sheet: t.sheets[k], x, w });
  }
  return parts;
};

export function step(w, input, now) {
  const events = [];
  const S = slots(input.agents);
  const present = new Set();
  for (const info of input.agents) {
    present.add(info.address);
    const slot = S.get(info.address);
    const kind = SCENE.trains[slot.line][slot.half], seed = info.seed ?? info.address;
    const wantedSheet = liveryFor(kind, seed, info.livery)?.sheet ?? kind;
    let t = w.trains.get(info.address);
    const moved = t && (t.slot.line !== slot.line || t.slot.half !== slot.half || t.slot.depth !== slot.depth || t.slot.count !== slot.count || input.width !== w.width);
    const pos = t ? posAt(t, now) : null;
    const repaint = !t || moved || (wantedSheet !== t.sheet && !rolling(t, now)
      && (Math.abs(pos - t.st.enter) < 0.5 || Math.abs(pos - t.st.exit) < 0.5));
    const sheet = repaint ? wantedSheet : t.sheet;
    const sheets = repaint ? carSheets(kind, sheet, seed, MAX_CARS) : t.sheets;
    const gap = SCENE.cars?.[kind]?.gap ?? 0;
    const available = room(input.width, slot, SCENE.center.tower);
    let fit = 0, size = SPRITES[`${sheet}.lit`].w;
    while (fit < sheets.length && size + gap + carWidth(sheets, fit) <= available) {
      size += gap + carWidth(sheets, fit);
      fit++;
    }
    const want = Math.min(info.helpers ?? 0, fit);
    if (!t) {
      const len = lengthOf(sheet, sheets, gap, want), st = stops(input.width, slot, len, SCENE.center.tower);
      t = { address: info.address, status: info.status, slot, kind, sheet, sheets, gap, cars: want, len, st, v: SPEED[kind], lap: 0, holdUntil: now, leaving: false };
      place(t, w.first ? stopFor(st, info.status) : st.enter, now);
      w.trains.set(info.address, t);
    } else {
      const cars = moved || !rolling(t, now) ? want : t.cars;
      const changed = cars !== t.cars || sheet !== t.sheet, old = t.st;
      const len = moved || changed ? lengthOf(sheet, sheets, gap, cars) : t.len;
      const st = moved || changed ? stops(input.width, slot, len, SCENE.center.tower) : t.st;
      Object.assign(t, { slot, kind, sheet, sheets, gap, cars, len, st, v: SPEED[kind], leaving: false });
      if (moved) place(t, stopFor(st, info.status), now);
      else if (changed) place(t, Math.abs(pos - old.enter) < 0.5 ? st.enter : Math.abs(pos - old.exit) < 0.5 ? st.exit : stopFor(st, info.status), now);
      if (t.status !== info.status && info.status === "done" && !w.first) { w.dones.push(now); events.push("bell"); }
    }
    t.status = info.status;
    t.info = info;
  }

  for (const [address, t] of w.trains) {
    const { st } = t;
    if (!present.has(address)) t.leaving = true;
    if (now >= t.seg.t0 + t.seg.dur && t.queue.length) { // the next leg of this run
      const leg = t.queue.shift();
      t.seg = { from: t.seg.to, to: leg.to, t0: now, dur: leg.dur };
    }
    const goal = t.leaving || t.status === "working" ? null : stopFor(st, t.status);
    let pos = posAt(t, now);
    if (rolling(t, now)) {
      const want = goal !== null && goal >= pos - 0.5 ? goal : st.exit;
      if (t.target !== want) run(t, want, want === goal, now);
      continue;
    }
    if (Math.abs(pos - st.exit) < 0.5) { // off the right edge: gone for good, or round to the left edge
      if (t.leaving) { w.trains.delete(address); continue; }
      place(t, st.enter, now);
      t.lap += 1;
      t.holdUntil = t.status === "working" ? now + gapMs(address, t.lap, w.gap) : now;
      pos = st.enter;
    }
    if (Math.abs(pos - st.enter) < 0.5) {
      if (t.leaving) { w.trains.delete(address); continue; }
      if (t.status !== "working") t.holdUntil = Math.min(t.holdUntil, now);
      if (now >= t.holdUntil && lineClear(w, t, now, input.width)) run(t, goal ?? st.exit, goal !== null, now, t.v);
    } else if (goal === null) run(t, st.exit, false, now);
    else if (goal > pos + 0.5) run(t, goal, true, now);
    else if (goal < pos - 0.5) run(t, st.exit, false, now); // the stop is behind: go round
  }

  w.dones = w.dones.filter((d) => now - d < PARTY.window);
  if (w.dones.length >= PARTY.count && now >= w.partyReadyAt) {
    w.party = { until: now + PARTY.length };
    w.partyReadyAt = now + PARTY.cooldown;
    w.dones = [];
  }
  if (w.party && now >= w.party.until) w.party = null;
  w.first = false;
  w.width = input.width;

  const all = [...w.trains.values()];
  const live = all.filter((t) => !t.leaving);
  const statuses = live.map((t) => t.status);
  const bySince = (a, b) => (a.info.since ?? Infinity) - (b.info.since ?? Infinity);
  const board = { west: [null, null, null], east: [null, null, null] };
  const cells = [[[], []], [[], []], [[], []]];
  const urgency = { blocked: 0, done: 1, working: 2, idle: 3 };
  for (const t of live) cells[t.slot.line][t.slot.half].push(t);
  cells.forEach((pair, line) => pair.forEach((trains, half) => {
    if (!trains.length) return;
    trains.sort((a, b) => urgency[a.status] - urgency[b.status]
      || ((a.status === "blocked" || a.status === "done") && bySince(a, b)) || a.slot.depth - b.slot.depth);
    const rows = trains.map((t) => {
      const w8 = t.info.since != null ? ` ${wait(now - t.info.since)}` : "";
      const [text, tone] = { working: ["ON TIME", "ok"], blocked: [`DELAYED${w8}`, "bad"], done: [`ARRIVED${w8}`, "good"] }[t.status] ?? ["IN YARD", "off"];
      return { address: t.address, name: t.info.name, text, tone };
    });
    (half ? board.east : board.west)[line] = { focus: rows[0].address, rows };
  }));
  const names = [null, null, null];
  const rule = { tab: ["tabIndex", "tabName"], space: ["spaceIndex", "spaceName"], program: [null, "programName"] }[input.levels];
  if (rule) for (const info of input.agents) {
    if (info.pinned) continue;
    const old = names[info.line];
    if (!old || (rule[0] && info[rule[0]] < old[rule[0]])) names[info.line] = info;
  }
  const signs = names.map((info) => info ? cut(info[rule[1]], 12) : null);
  const wakes = [...(w.party ? [w.party.until] : [])];
  for (const t of all) {
    if (rolling(t, now)) wakes.push(t.seg.t0 + t.seg.dur);
    else if (Math.abs(t.seg.to - t.st.enter) < 0.5) wakes.push(t.holdUntil > now ? t.holdUntil : now + HOLD_POLL); // waiting off screen
  }
  return {
    trains: all.map((t) => {
      const roll = rolling(t, now);
      const since = t.info.since;
      const waits = (t.status === "blocked" || t.status === "done") && since != null;
      return {
        // a new id per lap: the jump back to the left edge is a new element, so it is never animated
        id: `t:${t.address}:${t.lap}`, address: t.address, info: t.info, line: t.slot.line, sheet: t.sheet, len: t.len, parts: partsOf(t),
        frame: roll ? "roll" : t.status === "done" && Math.abs(t.seg.to - t.st.station) < 0.5 ? "open" : ACTIVE.includes(t.status) ? "lit" : "dark",
        seg: t.seg,
        balloon: t.status === "blocked" ? "alert" : t.status === "done" ? "parcel" : null,
        label: cut(t.info.name, 10) + ((t.info.helpers ?? 0) > t.cars ? ` +${t.info.helpers - t.cars}` : "") + (waits ? ` ${wait(now - since)}` : ""),
      };
    }),
    // red from the step the agent blocks, wherever its train is; the train stops when it gets there
    signals: live.map((t) => ({ id: `s:${t.slot.line}:${t.slot.half}:${t.slot.depth}`, line: t.slot.line, x: t.st.mast, red: t.status === "blocked" })),
    coconut: statuses.includes("blocked") ? "flag" : statuses.includes("done") ? "sit" : "nap",
    needs: [...live.filter((t) => t.status === "blocked").sort(bySince), ...live.filter((t) => t.status === "done").sort(bySince)].map((t) => t.address),
    board,
    signs,
    party: Boolean(w.party),
    events,
    nextWake: wakes.length ? Math.min(...wakes) : null,
  };
}
