import { test } from "node:test";
import assert from "node:assert/strict";
import { createWorld, step, posAt, trainName, legs, gapMs, GAP, ENTRY_CLEAR, MAX_CARS, SPEED, RAMP } from "../mods/herdr-sfmta/world.js";
import { slots, stops } from "../mods/herdr-sfmta/layout.js";
import { SPRITES, SCENE } from "../mods/herdr-sfmta/art.gen.js";
import { liveryFor } from "../mods/herdr-sfmta/livery.js";

const W = 1146;
const TABS = ["north", "north", "mid", "mid", "south", "south"];
const NAMES = ["MISSION", "CASTRO", "SUNSET", "HAIGHT", "MARINA", "PRESIDIO", "RICHMOND", "DOGPATCH"];
const agent = (i, status, since = null) => ({
  address: `t${i}`, status, since, tabName: TABS[i - 1], name: NAMES[i - 1], pane: `p${i}`, title: "", branch: null, focused: false,
  line: Math.floor((i - 1) / 2), half: (i - 1) % 2, rank: 0, helpers: 0, pinned: false,
  tabIndex: Math.floor((i - 1) / 2) + 1, spaceIndex: 0, spaceName: "main", programName: "omp",
});
const six = (statuses, since = null) => statuses.map((s, i) => agent(i + 1, s, since));
const IDLE = Array(6).fill("idle");
const only = (i, status) => six(IDLE.map((s, k) => (k === i - 1 ? status : s)));
const stopsOf = (agents, address) => {
  const slot = slots(agents).get(address);
  const a = agents.find((a) => a.address === address), kind = SCENE.trains[slot.line][slot.half];
  const sheet = liveryFor(kind, a.seed ?? address, a.livery)?.sheet ?? kind;
  const len = SPRITES[`${sheet}.lit`].w;
  return stops(W, slot, len, SCENE.center.tower);
};
const train = (v, address) => v.trains.find((t) => t.address === address);
// Steps the world at every wake from `from` until `until` (or until `stop(view, time)` is true); `each` sees every step.
function play(w, agents, from, until, { each, stop } = {}) {
  let t = from, v;
  for (;;) {
    v = step(w, { width: W, levels: "tab", agents }, t);
    each?.(v, t);
    if (stop?.(v, t)) return { v, t };
    if (v.nextWake == null || v.nextWake > until) break;
    t = Math.max(v.nextWake, t + 1);
  }
  return { v: step(w, { width: W, levels: "tab", agents }, until), t: until };
}
const at = (w, address, now) => posAt(w.trains.get(address), now);

const speeds = (run, x0) => run.map((l, i) => ((l.to - (i ? run[i - 1].to : x0)) / l.dur) * 1000);

test("legs: constant acceleration up, a cruise, constant braking; the pixels add up", () => {
  const run = legs(10, 510, 200, 0, true), s = speeds(run, 10), top = s.indexOf(Math.max(...s));
  assert.equal(run.at(-1).to, 510);
  assert.ok(Math.abs(s[top] - 200) < 1 && s[0] < 30 && s.at(-1) < 30);
  const up = s.slice(0, top), down = s.slice(top + 1);
  assert.ok(up.length > 3 && down.length > 3);
  const even = (list) => list.slice(1).every((v, i) => Math.abs(Math.abs(v - list[i]) - Math.abs(list[1] - list[0])) < 2);
  assert.ok(even(up) && even(down), "speed changes by the same amount every step");
  assert.ok(Math.abs(run[up.length - 1].to - 10 - RAMP) < 0.5, "full speed after RAMP px");
  const hop = legs(0, 30, 200, 0, true), h = speeds(hop, 0);
  assert.ok(Math.max(...h) < 200);
  assert.equal(hop.at(-1).to, 30);
  assert.deepEqual(legs(0, 300, 200, 200, false), [{ to: 300, dur: 1500 }]);
  assert.deepEqual(legs(50, 50, 200, 0, true), []);
  const late = speeds(legs(0, 10, 200, 200, true), 0);
  assert.ok(late[0] >= 100 && late.every((v, i) => !i || v < late[i - 1]), "too fast to stop at the usual rate: brakes harder from its speed");
});

test("a train sent elsewhere mid-launch keeps its speed", () => {
  const w = createWorld(), a = agent(1, "idle");
  step(w, { width: W, levels: "tab", agents: [a] }, 0);
  a.status = "done";
  step(w, { width: W, levels: "tab", agents: [a] }, 1);
  const t = w.trains.get("t1"), speed = (seg) => ((seg.to - seg.from) / seg.dur) * 1000;
  play(w, [a], 1, 60_000, { stop: () => speed(t.seg) > t.v / 3 });
  const before = speed(t.seg), now = t.seg.t0 + t.seg.dur / 2;
  a.status = "working";
  step(w, { width: W, levels: "tab", agents: [a] }, now);
  assert.ok(before > 20 && before < t.v);
  assert.ok(Math.abs(speed(t.seg) - before) < 25);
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
  const v = step(createWorld(), { width: W, levels: "tab", agents: a }, 0);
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
  step(w, { width: W, levels: "tab", agents: six(IDLE) }, 0);
  const a = only(1, "working");
  const st = stopsOf(a, "t1");
  let v = step(w, { width: W, levels: "tab", agents: a }, 1000);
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
  step(w, { width: W, levels: "tab", agents: six(IDLE) }, 0);
  const a = only(1, "blocked");
  const st = stopsOf(a, "t1");
  assert.ok(st.signal > st.yard);
  let v = step(w, { width: W, levels: "tab", agents: a }, 1000);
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
  step(w, { width: W, levels: "tab", agents: start }, 0);
  const a = only(1, "blocked");
  const st = stopsOf(a, "t1");
  assert.ok(st.signal < st.station);
  let v = step(w, { width: W, levels: "tab", agents: a }, 1000);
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
  step(w, { width: W, levels: "tab", agents: six(IDLE) }, 0);
  const work = only(1, "working");
  const st = stopsOf(work, "t1");
  const off = play(w, work, 1000, 60_000, { stop: (v) => train(v, "t1").id === "t:t1:1" });
  assert.equal(train(off.v, "t1").seg.to, st.enter);
  assert.equal(off.v.signals.find((s) => s.id === "s:0:0:0").red, false);
  const a = only(1, "blocked");
  let v = step(w, { width: W, levels: "tab", agents: a }, off.t + 500); // well inside the 10 s wait
  assert.equal(v.signals.find((s) => s.id === "s:0:0:0").red, true);
  assert.equal(train(v, "t1").frame, "roll", "no more waiting once it has to stop");
  ({ v } = play(w, a, off.t + 501, 120_000));
  assert.equal(train(v, "t1").seg.to, st.signal);
});

test("done to idle: a west train goes round to its yard and goes dark; an east train rolls straight on", () => {
  const w = createWorld();
  const done = six(["done", "done", ...IDLE.slice(2)]);
  step(w, { width: W, levels: "tab", agents: done }, 0);
  const a = six(IDLE);
  let v = step(w, { width: W, levels: "tab", agents: a }, 1000);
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
  assert.deepEqual(step(w, { width: W, levels: "tab", agents: only(2, "done") }, 0).events, []);
  assert.deepEqual(step(w, { width: W, levels: "tab", agents: six(["done", "done", ...IDLE.slice(2)]) }, 1000).events, ["bell"]);
  assert.deepEqual(step(w, { width: W, levels: "tab", agents: six(["done", "done", ...IDLE.slice(2)]) }, 2000).events, []);
});

test("a new agent comes in from the left; a removed one leaves by the right and is deleted", () => {
  const w = createWorld();
  step(w, { width: W, levels: "tab", agents: six(IDLE).slice(0, 5) }, 0);
  const a = six(IDLE);
  const st = stopsOf(a, "t6");
  let v = step(w, { width: W, levels: "tab", agents: a }, 1000);
  assert.equal(train(v, "t6").seg.from, st.enter);
  assert.equal(train(v, "t6").frame, "roll");
  assert.equal(w.trains.get("t6").target, st.yard);
  ({ v } = play(w, a, 1001, 60_000));
  assert.equal(train(v, "t6").seg.to, st.yard);
  v = step(w, { width: W, levels: "tab", agents: a.slice(0, 5) }, 61_000);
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
  step(w, { width: W, levels: "tab", agents: six(IDLE) }, 0);
  const finish = (n, at) => step(w, { width: W, levels: "tab", agents: six(IDLE.map((s, i) => (i < n ? "done" : s))) }, at);
  assert.equal(finish(1, 1000).party, false);
  assert.equal(finish(2, 2000).party, false);
  assert.equal(finish(3, 3000).party, true);
  step(w, { width: W, levels: "tab", agents: six(IDLE) }, 4000);
  for (let n = 1; n <= 3; n++) assert.equal(finish(n, 70_000 + n * 1000).party, false); // the first party is over; the cooldown holds
});

test("coconut, needs and the departure boards", () => {
  assert.equal(step(createWorld(), { width: W, levels: "tab", agents: six(IDLE) }, 0).coconut, "nap");
  assert.equal(step(createWorld(), { width: W, levels: "tab", agents: only(1, "working") }, 0).coconut, "nap");
  assert.equal(step(createWorld(), { width: W, levels: "tab", agents: only(1, "done") }, 0).coconut, "sit");
  assert.equal(step(createWorld(), { width: W, levels: "tab", agents: six(["done", "blocked", ...IDLE.slice(2)]) }, 0).coconut, "flag");
  const a = [agent(1, "working", 0), agent(2, "done", 500), agent(3, "blocked", 300_000), agent(4, "idle"), agent(5, "done", 100), agent(6, "blocked", 200_000)];
  const v = step(createWorld(), { width: W, levels: "tab", agents: a }, 600_000);
  assert.equal(v.coconut, "flag");
  assert.deepEqual(v.needs, ["t6", "t3", "t5", "t2"]);
  assert.deepEqual(v.board.west.map((c) => c.rows.map((r) => [r.name, r.text, r.tone])), [[["MISSION", "ON TIME", "ok"]], [["SUNSET", "DELAYED 5m", "bad"]], [["MARINA", "ARRIVED 9m", "good"]]]);
  assert.deepEqual(v.board.east.map((c) => c.rows.map((r) => [r.name, r.text, r.tone])), [[["CASTRO", "ARRIVED 9m", "good"]], [["HAIGHT", "IN YARD", "off"]], [["PRESIDIO", "DELAYED 6m", "bad"]]]);
  assert.deepEqual(v.signs, ["north", "mid", "south"]);
  assert.equal(train(v, "t3").label, "SUNSET 5m");
});

test("an all-idle settled scene never wakes", () => {
  const w = createWorld();
  step(w, { width: W, levels: "tab", agents: six(IDLE) }, 0);
  assert.equal(step(w, { width: W, levels: "tab", agents: six(IDLE) }, 5000).nextWake, null);
});

test("a board cell keeps every train, with the longest-blocked train as its focus", () => {
  const agents = [agent(1, "idle"), agent(2, "blocked", 100), agent(3, "done", 0), agent(4, "working"),
    agent(5, "blocked", 0), agent(6, "done", 100), agent(7, "working")]
    .map((a, rank) => ({ ...a, line: 0, half: 0, rank }));
  const v = step(createWorld(), { width: W, levels: "tab", agents }, 1000);
  assert.deepEqual(v.board.west[0].rows.map((r) => r.address), ["t5", "t2", "t3", "t6", "t4", "t7", "t1"]);
  assert.equal(v.board.west[0].focus, "t5");
  assert.equal(v.board.west[1], null);
  assert.deepEqual(v.board.east, [null, null, null]);
});

test("signs follow the level rule, ignoring pinned trains", () => {
  const agents = six(IDLE);
  assert.deepEqual(step(createWorld(), { width: W, levels: "spread", agents }, 0).signs, [null, null, null]);
  assert.deepEqual(step(createWorld(), { width: W, levels: "space", agents }, 0).signs, ["main", "main", "main"]);
  const named = [{ ...agent(1, "idle"), pinned: true, tabName: "pinned", spaceName: "pinned" },
    { ...agent(2, "idle"), tabIndex: 5, tabName: "later", spaceIndex: 5, spaceName: "later", programName: "Claude" },
    { ...agent(3, "idle"), line: 0, tabIndex: 2, tabName: "earlier", spaceIndex: 2, spaceName: "earlier", programName: "Codex" }];
  assert.deepEqual(step(createWorld(), { width: W, levels: "tab", agents: named }, 0).signs, ["earlier", null, null]);
  assert.deepEqual(step(createWorld(), { width: W, levels: "space", agents: named }, 0).signs, ["earlier", null, null]);
  assert.deepEqual(step(createWorld(), { width: W, levels: "program", agents: named }, 0).signs, ["Claude", null, null]);
});

test("helper cars fit their block, with undisplayed helpers on the label", () => {
  const w = createWorld();
  const a = { ...agent(1, "idle"), helpers: 2 }, gap = SCENE.cars["bart-classic"].gap;
  let t = train(step(w, { width: W, levels: "tab", agents: [a] }, 0), a.address);
  const widths = t.parts.map((p) => SPRITES[`${p.sheet}.lit`].w);
  assert.equal(t.parts.length, 3);
  assert.equal(t.len, widths.reduce((sum, width) => sum + width, 2 * gap));
  assert.deepEqual(t.parts.map((p) => p.x), [widths[1] + widths[2] + 2 * gap, widths[2] + gap, 0]);
  assert.equal(t.seg.to, stops(W, slots([a]).get(a.address), t.len, SCENE.center.tower).yard);
  assert.equal(t.label, "MISSION");
  a.helpers = 7;
  t = train(step(w, { width: W, levels: "tab", agents: [a] }, 1), a.address);
  assert.equal(t.parts.length, MAX_CARS + 1);
  assert.equal(t.label, "MISSION +3");
  t = train(step(w, { width: 400, levels: "tab", agents: [a, { ...agent(2, "idle"), half: 0, rank: 1 }] }, 2), a.address);
  assert.ok(t.parts.length < MAX_CARS + 1);
  assert.equal(t.label, `MISSION +${a.helpers - (t.parts.length - 1)}`);
});

test("a rolling train gains helper cars only after wrapping off screen", () => {
  const w = createWorld();
  const a = { ...agent(1, "working") };
  let v = step(w, { width: W, levels: "tab", agents: [a] }, 0);
  const first = train(v, a.address), now = first.seg.t0 + first.seg.dur / 2;
  a.helpers = 2;
  v = step(w, { width: W, levels: "tab", agents: [a] }, now);
  assert.equal(train(v, a.address).parts.length, 1);
  const wrapped = play(w, [a], now + 1, 60_000, { stop: (v) => train(v, a.address).id === "t:t1:1" });
  assert.equal(train(wrapped.v, a.address).id, "t:t1:1");
  assert.equal(train(wrapped.v, a.address).parts.length, 3);
  assert.equal(train(wrapped.v, a.address).seg.to, -train(wrapped.v, a.address).len - 8);
});

test("the next pass enters at the kind's full speed", () => {
  const w = createWorld();
  const a = [agent(1, "working")];
  const entry = play(w, a, 0, 60_000, { stop: (v) => train(v, "t1").id === "t:t1:1" && train(v, "t1").frame === "roll" });
  const t = w.trains.get("t1");
  assert.equal(train(entry.v, "t1").id, "t:t1:1");
  assert.equal(t.seg.from, t.st.enter);
  assert.ok(Math.abs((t.seg.to - t.seg.from) / t.seg.dur * 1000 - SPEED[t.kind]) < 0.1);
});

test("a streetcar keeps its seeded paint and follower sheets across steps", () => {
  const w = createWorld(), a = { ...agent(4, "idle"), seed: "a", helpers: 2 };
  const first = train(step(w, { width: W, agents: [a] }, 0), a.address);
  assert.equal(first.sheet, liveryFor("fline", "a").sheet);
  for (const now of [1, 1000, 10_000]) {
    const next = train(step(w, { width: W, agents: [a] }, now), a.address);
    assert.equal(next.sheet, first.sheet);
    assert.deepEqual(next.parts, first.parts);
  }
  const fallback = { ...agent(4, "idle"), livery: "not-a-livery" };
  const t = train(step(createWorld(), { width: W, agents: [fallback] }, 0), fallback.address);
  assert.equal(t.sheet, liveryFor("fline", fallback.address).sheet);
});

test("a visible streetcar takes a new paint only after running off screen", () => {
  const w = createWorld(), a = { ...agent(4, "idle"), seed: "a", livery: "muni", helpers: 2 };
  const first = train(step(w, { width: W, agents: [a] }, 0), a.address);
  a.livery = "boat";
  const waiting = train(step(w, { width: W, agents: [a] }, 1), a.address);
  assert.equal(waiting.sheet, "fline");
  assert.deepEqual(waiting.parts, first.parts);
  assert.equal(waiting.len, first.len);
  a.status = "working";
  const wrapped = play(w, [a], 2, 60_000, {
    each: (v) => {
      const t = train(v, a.address);
      if (t.id === "t:t4:0") {
        assert.equal(t.sheet, "fline");
        assert.equal(t.len, first.len);
      }
    },
    stop: (v) => train(v, a.address).id === "t:t4:1",
  });
  const painted = train(wrapped.v, a.address);
  assert.equal(painted.id, "t:t4:1");
  assert.equal(painted.sheet, "fline-boat");
  assert.equal(painted.seg.to, -painted.len - 8);
  const returning = play(w, [a], wrapped.t + 1, 90_000, {
    stop: (v) => train(v, a.address).id === "t:t4:1" && train(v, a.address).frame === "roll",
  });
  assert.equal(train(returning.v, a.address).sheet, "fline-boat");
  assert.equal(train(returning.v, a.address).frame, "roll");
});

test("a cable car's helper trailers match its paint and use their own widths", () => {
  const a = { ...agent(3, "idle"), livery: "powell-blue", helpers: 2 };
  const t = train(step(createWorld(), { width: W, agents: [a] }, 0), a.address);
  assert.deepEqual(t.parts.map((p) => p.sheet), ["cable-powell-blue", "cable-trailer-powell-blue", "cable-trailer-powell-blue"]);
  assert.equal(t.len, t.parts.reduce((len, p) => len + SPRITES[`${p.sheet}.lit`].w, 0));
});

test("new BART ignores other kinds' pins and its BARTy pin brings matching middle cars", () => {
  const w = createWorld(), a = { ...agent(2, "idle"), seed: "a", livery: "boat", helpers: 2 };
  const first = train(step(w, { width: W, agents: [a] }, 0), a.address);
  assert.equal(first.sheet, "bart-new");
  assert.deepEqual(first.parts.map((p) => p.sheet), ["bart-new", "bart-new-car", "bart-new-car"]);
  a.seed = "b";
  a.livery = "powell-blue";
  const next = train(step(w, { width: W, agents: [a] }, 1), a.address);
  assert.deepEqual(next.parts, first.parts);
  assert.equal(next.len, first.len);
  const barty = { ...a, livery: "barty" };
  const wrapped = train(step(createWorld(), { width: W, agents: [barty] }, 0), barty.address);
  assert.deepEqual(wrapped.parts.map((p) => p.sheet), ["bart-barty", "bart-barty-car", "bart-barty-car"]);
});

test("a boat streetcar cruises at the streetcar kind's speed", () => {
  const w = createWorld(), a = { ...agent(4, "working"), livery: "boat" };
  const entry = play(w, [a], 0, 60_000, {
    stop: (v) => train(v, a.address).id === "t:t4:1" && train(v, a.address).frame === "roll",
  });
  const t = w.trains.get(a.address);
  assert.equal(train(entry.v, a.address).sheet, "fline-boat");
  assert.equal(t.v, SPEED.fline);
  assert.ok(Math.abs((t.seg.to - t.seg.from) / t.seg.dur * 1000 - SPEED.fline) < 0.1);
});

test("re-placement applies pending paint and recomputes the train's stop", () => {
  const w = createWorld(), a = { ...agent(4, "idle"), livery: "muni", helpers: 2 };
  step(w, { width: W, agents: [a] }, 0);
  a.livery = "boat";
  const t = train(step(w, { width: W + 100, agents: [a] }, 1), a.address);
  assert.equal(t.sheet, "fline-boat");
  assert.equal(t.len, t.parts.reduce((len, p) => len + SPRITES[`${p.sheet}.lit`].w, (t.parts.length - 1) * SCENE.cars.fline.gap));
  assert.equal(t.seg.to, stops(W + 100, slots([a]).get(a.address), t.len, SCENE.center.tower).yard);
});

test("train names prefer session, pane, named tab, telling title, then program", () => {
  const a = { title: "π 🖼️ MISSION: resize", paneName: "CASTRO", tabName: "SUNSET", tabNamed: true, programName: "Claude", programKey: "claude", app: "shell", address: "box/t1" };
  assert.equal(trainName(a), "MISSION");
  assert.equal(trainName({ ...a, title: "✳ Fix login" }), "CASTRO");
  assert.equal(trainName({ ...a, title: "✳ Fix login", paneName: "" }), "SUNSET");
  assert.equal(trainName({ ...a, title: "✳ Fix login", paneName: "", tabNamed: false }), "Fix login");
  const unnamed = { ...a, paneName: "", tabNamed: false };
  for (const title of ["/home/project", "~/project", "C:\\project", "box/t1", "Claude", "claude", "user@box", ""]) {
    assert.equal(trainName({ ...unnamed, title }), "Claude", title);
  }
  assert.equal(trainName({ ...unnamed, title: "[ ! ] Fix login" }), "Fix login");
  assert.equal(trainName({ ...unnamed, title: "[web] login" }), "[web] login");
  assert.equal(trainName({ ...unnamed, title: "🔴 login" }), "🔴 login");
  assert.equal(trainName({ title: "/", app: "shell", tabName: "north" }), "shell");
  assert.equal(trainName({ title: "/", tabName: "north" }), "north");
  assert.equal(trainName({}), "");
});
