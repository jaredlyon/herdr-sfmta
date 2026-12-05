import { test } from "node:test";
import assert from "node:assert/strict";
import { createWorld, step, posAt, trainName, legs, gapMs, GAP, ENTRY_CLEAR } from "../mods/herdr-sfmta/world.js";
import { slots, stops } from "../mods/herdr-sfmta/layout.js";
import { SPRITES, SCENE } from "../mods/herdr-sfmta/art.gen.js";

const W = 1146;
const TABS = ["rhea", "rhea", "athena", "athena", "side", "side"];
const agent = (i, status, since = null) => ({ address: `t${i}`, status, since, tab: TABS[i - 1], tabName: TABS[i - 1], name: `A${i}`, pane: `p${i}`, title: "", branch: null, focused: false });
const six = (statuses, since = null) => statuses.map((s, i) => agent(i + 1, s, since));
const IDLE = Array(6).fill("idle");
const only = (i, status) => six(IDLE.map((s, k) => (k === i - 1 ? status : s)));
const stopsOf = (agents, address) => {
  const slot = slots(agents).get(address);
  const len = SPRITES[`${SCENE.trains[slot.line][slot.half]}.lit`].w;
  return stops(W, slot, len, SCENE.center.tower);
};
const train = (v, address) => v.trains.find((t) => t.address === address);
// Steps the world at every wake from `from` until `until` (or until `stop(view, time)` is true); `each` sees every step.
function play(w, agents, from, until, { each, stop } = {}) {
  let t = from, v;
  for (;;) {
    v = step(w, { width: W, agents }, t);
    each?.(v, t);
    if (stop?.(v, t)) return { v, t };
    if (v.nextWake == null || v.nextWake > until) break;
    t = Math.max(v.nextWake, t + 1);
  }
  return { v: step(w, { width: W, agents }, until), t: until };
}
const at = (w, address, now) => posAt(w.trains.get(address), now);

test("legs: ramp up, cruise, brake; the pixels add up", () => {
  const run = legs(10, 510, 200, 0, true);
  assert.deepEqual(run.map((l) => l.f), [0.2, 0.45, 0.7, 1, 0.7, 0.45, 0.2]);
  assert.equal(run.at(-1).to, 510);
  let x = 10, sum = 0;
  for (const l of run) { assert.ok(l.to > x && l.dur >= 1); sum += l.to - x; x = l.to; }
  assert.equal(Math.round(sum), 500);
  const hop = legs(0, 30, 200, 0, true);
  assert.ok(hop.every((l) => l.f < 1));
  assert.equal(hop.at(-1).to, 30);
  assert.deepEqual(legs(0, 300, 200, 1, false), [{ to: 300, dur: 1500, f: 1 }]);
  assert.deepEqual(legs(50, 50, 200, 0, true), []);
});

test("gaps stay inside GAP and differ between laps", () => {
  const gaps = Array.from({ length: 20 }, (_, lap) => gapMs("t1", lap));
  assert.ok(gaps.every((g) => g >= GAP[0] && g <= GAP[1]));
  assert.ok(new Set(gaps).size > 10);
  const g = gapMs("t1", 3, [2000, 5000]);
  assert.ok(g >= 2000 && g <= 5000);
});

test("first load places trains at the stop for their status", () => {
  const a = six(["idle", "blocked", "done", "idle", "idle", "idle"]);
  const v = step(createWorld(), { width: W, agents: a }, 0);
  assert.equal(train(v, "t1").seg.to, stopsOf(a, "t1").yard);
  assert.equal(train(v, "t1").frame, "dark");
  assert.equal(train(v, "t2").seg.to, stopsOf(a, "t2").signal);
  assert.equal(train(v, "t2").frame, "lit");
  assert.equal(train(v, "t3").seg.to, stopsOf(a, "t3").station);
  assert.equal(train(v, "t3").frame, "open");
  assert.deepEqual(v.events, []);
});

test("a working train runs off the right edge, waits 10 to 20 s off screen and comes in from the left; it never reverses", () => {
  const w = createWorld();
  step(w, { width: W, agents: six(IDLE) }, 0);
  const a = only(1, "working");
  const st = stopsOf(a, "t1");
  let v = step(w, { width: W, agents: a }, 1000);
  assert.equal(train(v, "t1").frame, "roll");
  assert.equal(w.trains.get("t1").target, st.exit);
  assert.equal(train(v, "t1").id, "t:t1:0");
  const marks = {}; // lap -> { wrapped, started, ended }
  play(w, a, 1001, 180_000, {
    each: (v, t) => {
      for (const x of v.trains) assert.ok(x.seg.to >= x.seg.from, "a leg never runs backwards");
      const x = train(v, "t1"), lap = Number(x.id.split(":")[2]);
      const m = (marks[lap] ??= {});
      m.wrapped ??= t;
      if (x.frame === "roll") m.started ??= t;
      if (lap > 0 && m.started !== undefined && x.frame !== "roll" && Math.abs(x.seg.to - st.exit) < 1) m.ended ??= t;
    },
  });
  assert.ok(Object.keys(marks).length >= 5, "several laps in three minutes");
  for (const lap of [1, 2, 3]) {
    const m = marks[lap];
    const gap = m.started - m.wrapped;
    assert.ok(gap >= 10_000 && gap <= 20_000 + 300, `lap ${lap} waited ${gap} ms`);
    const crossing = marks[lap + 1].wrapped - m.started;
    assert.ok(crossing >= 5000 && crossing <= 8000, `a BART crossing took ${crossing} ms`);
  }
});

test("blocked with the signal ahead: the train brakes straight into it", () => {
  const w = createWorld();
  step(w, { width: W, agents: six(IDLE) }, 0);
  const a = only(1, "blocked");
  const st = stopsOf(a, "t1");
  assert.ok(st.signal > st.yard);
  let v = step(w, { width: W, agents: a }, 1000);
  assert.equal(v.signals.find((s) => s.id === "s:0:0:0").red, true);
  assert.equal(w.trains.get("t1").target, st.signal);
  ({ v } = play(w, a, 1001, 60_000));
  assert.equal(train(v, "t1").id, "t:t1:0");
  assert.equal(train(v, "t1").seg.to, st.signal);
  assert.equal(train(v, "t1").frame, "lit");
  assert.equal(train(v, "t1").balloon, "alert");
  assert.equal(v.nextWake, null);
});

test("blocked after passing the signal: the train goes round without waiting and stops at it", () => {
  const w = createWorld();
  const start = only(1, "done"); // standing at the station, past the signal
  step(w, { width: W, agents: start }, 0);
  const a = only(1, "blocked");
  const st = stopsOf(a, "t1");
  assert.ok(st.signal < st.station);
  let v = step(w, { width: W, agents: a }, 1000);
  assert.equal(w.trains.get("t1").target, st.exit);
  const wrap = play(w, a, 1001, 60_000, { stop: (v) => train(v, "t1").id === "t:t1:1" });
  assert.equal(train(wrap.v, "t1").frame, "roll", "comes straight back in");
  assert.equal(train(wrap.v, "t1").seg.from, st.enter);
  ({ v } = play(w, a, wrap.t + 1, 60_000));
  assert.equal(train(v, "t1").seg.to, st.signal);
  assert.equal(train(v, "t1").frame, "lit");
});

test("the signal turns red in the step the agent blocks, even with its train off screen", () => {
  const w = createWorld();
  step(w, { width: W, agents: six(IDLE) }, 0);
  const work = only(1, "working");
  const st = stopsOf(work, "t1");
  const off = play(w, work, 1000, 60_000, { stop: (v) => train(v, "t1").id === "t:t1:1" });
  assert.equal(train(off.v, "t1").seg.to, st.enter);
  assert.equal(off.v.signals.find((s) => s.id === "s:0:0:0").red, false);
  const a = only(1, "blocked");
  let v = step(w, { width: W, agents: a }, off.t + 500); // well inside the 10 s wait
  assert.equal(v.signals.find((s) => s.id === "s:0:0:0").red, true);
  assert.equal(train(v, "t1").frame, "roll", "no more waiting once it has to stop");
  ({ v } = play(w, a, off.t + 501, 120_000));
  assert.equal(train(v, "t1").seg.to, st.signal);
});

test("done to idle: a west train goes round to its yard and goes dark; an east train rolls straight on", () => {
  const w = createWorld();
  const done = six(["done", "done", ...IDLE.slice(2)]);
  step(w, { width: W, agents: done }, 0);
  const a = six(IDLE);
  let v = step(w, { width: W, agents: a }, 1000);
  assert.equal(w.trains.get("t1").target, stopsOf(a, "t1").exit);
  assert.equal(w.trains.get("t2").target, stopsOf(a, "t2").yard);
  ({ v } = play(w, a, 1001, 120_000));
  assert.equal(train(v, "t1").id, "t:t1:1");
  assert.equal(train(v, "t1").seg.to, stopsOf(a, "t1").yard);
  assert.equal(train(v, "t1").frame, "dark");
  assert.equal(train(v, "t2").id, "t:t2:0");
  assert.equal(train(v, "t2").seg.to, stopsOf(a, "t2").yard);
  assert.equal(train(v, "t2").frame, "dark");
  assert.equal(v.nextWake, null);
});

test("a train comes in only when the rolling trains on its line are past the entry zone", () => {
  const w = createWorld({ gap: [500, 1500] });
  const a = six(["working", "working", ...IDLE.slice(2)]);
  let entries = 0;
  play(w, a, 0, 120_000, {
    each: (v, t) => {
      for (const x of v.trains) {
        const st = stopsOf(a, x.address);
        if (x.frame !== "roll" || x.seg.from !== st.enter || x.seg.t0 !== t) continue;
        entries++;
        for (const o of v.trains) {
          if (o !== x && o.line === x.line && o.frame === "roll") assert.ok(at(w, o.address, t) >= ENTRY_CLEAR * W, "the line was clear");
        }
      }
    },
  });
  assert.ok(entries > 6);
});

test("the bell rings on done but not on first load", () => {
  const w = createWorld();
  assert.deepEqual(step(w, { width: W, agents: only(2, "done") }, 0).events, []);
  assert.deepEqual(step(w, { width: W, agents: six(["done", "done", ...IDLE.slice(2)]) }, 1000).events, ["bell"]);
  assert.deepEqual(step(w, { width: W, agents: six(["done", "done", ...IDLE.slice(2)]) }, 2000).events, []);
});

test("a new agent comes in from the left; a removed one leaves by the right and is deleted", () => {
  const w = createWorld();
  step(w, { width: W, agents: six(IDLE).slice(0, 5) }, 0);
  const a = six(IDLE);
  const st = stopsOf(a, "t6");
  let v = step(w, { width: W, agents: a }, 1000);
  assert.equal(train(v, "t6").seg.from, st.enter);
  assert.equal(train(v, "t6").frame, "roll");
  assert.equal(w.trains.get("t6").target, st.yard);
  ({ v } = play(w, a, 1001, 60_000));
  assert.equal(train(v, "t6").seg.to, st.yard);
  v = step(w, { width: W, agents: a.slice(0, 5) }, 61_000);
  assert.equal(w.trains.get("t6").leaving, true);
  assert.equal(w.trains.get("t6").target, st.exit);
  assert.equal(v.signals.length, 5);
  ({ v } = play(w, a.slice(0, 5), 61_001, 120_000));
  assert.equal(train(v, "t6"), undefined);
  assert.equal(w.trains.has("t6"), false);
  assert.equal(v.nextWake, null);
});

test("three dones in five minutes throw one party per cooldown", () => {
  const w = createWorld();
  step(w, { width: W, agents: six(IDLE) }, 0);
  const finish = (n, at) => step(w, { width: W, agents: six(IDLE.map((s, i) => (i < n ? "done" : s))) }, at);
  assert.equal(finish(1, 1000).party, false);
  assert.equal(finish(2, 2000).party, false);
  assert.equal(finish(3, 3000).party, true);
  step(w, { width: W, agents: six(IDLE) }, 4000);
  for (let n = 1; n <= 3; n++) assert.equal(finish(n, 70_000 + n * 1000).party, false); // the first party is over; the cooldown holds
});

test("coconut, needs and the departure boards", () => {
  assert.equal(step(createWorld(), { width: W, agents: six(IDLE) }, 0).coconut, "nap");
  assert.equal(step(createWorld(), { width: W, agents: only(1, "working") }, 0).coconut, "nap");
  assert.equal(step(createWorld(), { width: W, agents: only(1, "done") }, 0).coconut, "sit");
  assert.equal(step(createWorld(), { width: W, agents: six(["done", "blocked", ...IDLE.slice(2)]) }, 0).coconut, "flag");
  const a = [agent(1, "working", 0), agent(2, "done", 500), agent(3, "blocked", 300_000), agent(4, "idle"), agent(5, "done", 100), agent(6, "blocked", 200_000)];
  const v = step(createWorld(), { width: W, agents: a }, 600_000);
  assert.equal(v.coconut, "flag");
  assert.deepEqual(v.needs, ["t6", "t3", "t5", "t2"]);
  assert.deepEqual(v.board.west.map((r) => [r.name, r.text, r.tone]), [["A1", "ON TIME", "ok"], ["A3", "DELAYED 5m", "bad"], ["A5", "ARRIVED 9m", "good"]]);
  assert.deepEqual(v.board.east.map((r) => [r.name, r.text, r.tone]), [["A2", "ARRIVED 9m", "good"], ["A4", "IN YARD", "off"], ["A6", "DELAYED 6m", "bad"]]);
  assert.deepEqual(v.signs, ["rhea", "athena", "side"]);
  assert.equal(train(v, "t3").label, "A3 5m");
});

test("an all-idle settled scene never wakes", () => {
  const w = createWorld();
  step(w, { width: W, agents: six(IDLE) }, 0);
  assert.equal(step(w, { width: W, agents: six(IDLE) }, 5000).nextWake, null);
});

test("train names come from the omp session name, else the tab", () => {
  assert.equal(trainName("π 🖼️ IMAGE: resize", "tab"), "IMAGE");
  assert.equal(trainName("zsh", "side"), "side");
});
