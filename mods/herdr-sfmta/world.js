// Decides where every train is and what the station shows. Pure: step() is called on every render
// with Herdr's agents and returns a view plus `nextWake`, the next time the scene changes by itself.
import { slots, stops } from "./layout.js";
import { SPRITES, SCENE } from "./art.gen.js";

export const SPEED = 40;      // art px per second
export const DWELL = 1500;    // ms stopped at each end of a working shuttle
export const PARTY = { count: 3, window: 300_000, length: 60_000, cooldown: 1_800_000 };
export const trainName = (title, tabName) =>
  /^π(.*?\p{L}.*?)(?::\s|$)/u.exec(title || "")?.[1].replace(/[^\p{L}\p{N} _.-]/gu, "").trim() || tabName || "";
export const wait = (ms) => (ms < 3_600_000 ? `${Math.floor(ms / 60_000)}m` : `${Math.floor(ms / 3_600_000)}h`);
export const posAt = (t, now) => {
  const { from, to, t0, dur } = t.seg;
  const p = dur ? Math.min(1, Math.max(0, (now - t0) / dur)) : 1;
  const e = p < 0.5 ? 2 * p * p : 1 - (2 - 2 * p) ** 2 / 2;
  return from + (to - from) * e;
};

const moving = (t, now) => now < t.seg.t0 + t.seg.dur;
const cut = (s, n) => (s ?? "").slice(0, n);
const ACTIVE = ["working", "blocked", "done"];

function moveTo(t, x, now) {
  const from = posAt(t, now);
  if (Math.abs(x - from) < 0.5) return;
  t.seg = { from, to: x, t0: now, dur: Math.max(600, Math.round((Math.abs(x - from) / SPEED) * 1000)) };
}

const stopFor = (st, status) => (status === "blocked" ? st.signal : status === "done" ? st.station : st.yard);
const place = (t, x, now) => { t.seg = { from: x, to: x, t0: now, dur: 0 }; t.dwellUntil = undefined; };

export function createWorld() {
  return { trains: new Map(), first: true, width: null, dones: [], party: null, partyReadyAt: 0 };
}

export function step(w, input, now) {
  const events = [];
  const S = slots(input.agents);
  const present = new Set();
  for (const info of input.agents) {
    present.add(info.address);
    const slot = S.get(info.address);
    const sheet = SCENE.trains[slot.line][slot.half];
    const len = SPRITES[`${sheet}.lit`].w;
    const st = stops(input.width, slot, len, SCENE.center.tower);
    let t = w.trains.get(info.address);
    let changed = false;
    if (!t) {
      t = { address: info.address, status: info.status, slot, sheet, len, st };
      place(t, w.first ? stopFor(st, info.status) : st.off, now);
      w.trains.set(info.address, t);
      changed = true;
    } else {
      const moved = t.slot.line !== slot.line || t.slot.half !== slot.half || t.slot.depth !== slot.depth || t.slot.count !== slot.count;
      Object.assign(t, { slot, sheet, len, st, leaving: false });
      if (moved || input.width !== w.width) place(t, stopFor(st, info.status), now);
      if (t.status !== info.status) {
        changed = true;
        t.dwellUntil = undefined;
        if (info.status === "done" && !w.first) { w.dones.push(now); events.push("bell"); }
      }
    }
    t.status = info.status;
    t.info = info;
    if (info.status === "working") {
      if (!moving(t, now)) {
        if (t.dwellUntil === undefined) t.dwellUntil = now + (changed ? 0 : DWELL);
        if (now >= t.dwellUntil) {
          moveTo(t, Math.abs(posAt(t, now) - st.station) < 1 ? st.yard : st.station, now);
          t.dwellUntil = undefined;
        }
      }
    } else moveTo(t, stopFor(st, info.status), now);
  }
  for (const [address, t] of w.trains) {
    if (present.has(address)) continue;
    t.leaving = true;
    moveTo(t, t.st.off, now);
    if (!moving(t, now)) w.trains.delete(address);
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
  const signs = [null, null, null];
  for (const t of live) {
    const { line, half, depth } = t.slot;
    if (signs[line] === null && depth === 0 && half === 0) signs[line] = cut(t.info.tabName, 12);
    if (depth !== 0) continue;
    const w8 = t.info.since != null ? ` ${wait(now - t.info.since)}` : "";
    const [text, tone] = { working: ["ON TIME", "ok"], blocked: [`DELAYED${w8}`, "bad"], done: [`ARRIVED${w8}`, "good"] }[t.status] ?? ["IN YARD", "off"];
    (half ? board.east : board.west)[line] = { address: t.address, name: t.info.name, text, tone };
  }
  const wakes = [
    ...all.filter((t) => moving(t, now)).map((t) => t.seg.t0 + t.seg.dur),
    ...all.map((t) => t.dwellUntil).filter((x) => x !== undefined && x > now),
    ...(w.party ? [w.party.until] : []),
  ];
  return {
    trains: all.map((t) => {
      const mv = moving(t, now);
      const since = t.info.since;
      const waits = (t.status === "blocked" || t.status === "done") && since != null;
      return {
        id: `t:${t.address}`, address: t.address, info: t.info, line: t.slot.line, sheet: t.sheet, flip: t.slot.half === 1, len: t.len,
        frame: t.status === "done" && !mv && !t.leaving ? "open" : mv || ACTIVE.includes(t.status) ? "lit" : "dark",
        seg: t.seg,
        balloon: t.status === "blocked" ? "alert" : t.status === "done" ? "parcel" : null,
        label: cut(t.info.name, 10) + (waits ? ` ${wait(now - since)}` : ""),
      };
    }),
    signals: live.map((t) => ({ id: `s:${t.slot.line}:${t.slot.half}:${t.slot.depth}`, line: t.slot.line, x: t.st.mast, red: t.status === "blocked" })),
    coconut: statuses.includes("blocked") ? "flag" : statuses.some((s) => s !== "idle") ? "sit" : "nap",
    needs: [...live.filter((t) => t.status === "blocked").sort(bySince), ...live.filter((t) => t.status === "done").sort(bySince)].map((t) => t.address),
    board,
    signs,
    party: Boolean(w.party),
    events,
    nextWake: wakes.length ? Math.min(...wakes) : null,
  };
}
