import { test } from "node:test";
import assert from "node:assert/strict";
import { createWorld, step, posAt, trainName, DWELL } from "../mods/herdr-sfmta/world.js";
import { slots, stops } from "../mods/herdr-sfmta/layout.js";
import { SPRITES, SCENE } from "../mods/herdr-sfmta/art.gen.js";

const W = 1146;
const TABS = ["rhea", "rhea", "athena", "athena", "side", "side"];
const agent = (i, status, since = null) => ({ address: `t${i}`, status, since, tab: TABS[i - 1], tabName: TABS[i - 1], name: `A${i}`, pane: `p${i}`, title: "", branch: null, focused: false });
const six = (statuses, since = null) => statuses.map((s, i) => agent(i + 1, s, since));
const stopsOf = (agents, address) => {
  const slot = slots(agents).get(address);
  const len = SPRITES[`${SCENE.trains[slot.line][slot.half]}.lit`].w;
  return stops(W, slot, len, SCENE.center.tower);
};
const train = (v, address) => v.trains.find((t) => t.address === address);
const IDLE = Array(6).fill("idle");

test("first load places trains at the stop for their status", () => {
  const a = six(["idle", "blocked", "done", "idle", "idle", "idle"]);
  const v = step(createWorld(), { width: W, agents: a }, 0);
  assert.equal(train(v, "t1").seg.to, stopsOf(a, "t1").yard);
  assert.equal(train(v, "t2").seg.to, stopsOf(a, "t2").signal);
  assert.equal(train(v, "t3").seg.to, stopsOf(a, "t3").station);
  assert.equal(train(v, "t3").frame, "open");
  assert.deepEqual(v.events, []);
});

test("a working train shuttles: station, dwell, back to the yard", () => {
  const w = createWorld();
  let a = six(IDLE);
  step(w, { width: W, agents: a }, 0);
  a = six(["working", ...IDLE.slice(1)]);
  const st = stopsOf(a, "t1");
  let v = step(w, { width: W, agents: a }, 1000);
  const t = train(v, "t1");
  assert.equal(t.seg.to, st.station);
  assert.equal(t.frame, "lit");
  const arrive = t.seg.t0 + t.seg.dur;
  v = step(w, { width: W, agents: a }, arrive);
  assert.equal(v.nextWake, arrive + DWELL);
  v = step(w, { width: W, agents: a }, arrive + DWELL);
  assert.equal(train(v, "t1").seg.to, st.yard);
});

test("working to blocked mid-run retargets from where the train is", () => {
  const w = createWorld();
  step(w, { width: W, agents: six(IDLE) }, 0);
  let v = step(w, { width: W, agents: six(["working", ...IDLE.slice(1)]) }, 1000);
  const t = w.trains.get("t1");
  const mid = 1000 + t.seg.dur / 3;
  const here = posAt(t, mid);
  const a = six(["blocked", ...IDLE.slice(1)]);
  v = step(w, { width: W, agents: a }, mid);
  assert.equal(train(v, "t1").seg.from, here);
  assert.equal(train(v, "t1").seg.to, stopsOf(a, "t1").signal);
  assert.equal(train(v, "t1").balloon, "alert");
  assert.equal(v.signals.find((s) => s.line === 0 && s.id.startsWith("s:0:0")).red, true);
});

test("done to idle rolls back to the yard and goes dark; the bell rings on done", () => {
  const w = createWorld();
  step(w, { width: W, agents: six(IDLE) }, 0);
  let v = step(w, { width: W, agents: six(["done", ...IDLE.slice(1)]) }, 1000);
  assert.deepEqual(v.events, ["bell"]);
  assert.equal(train(v, "t1").frame, "lit"); // rolling to the station
  const t = w.trains.get("t1");
  v = step(w, { width: W, agents: six(["done", ...IDLE.slice(1)]) }, t.seg.t0 + t.seg.dur);
  assert.equal(train(v, "t1").frame, "open");
  v = step(w, { width: W, agents: six(IDLE) }, t.seg.t0 + t.seg.dur + 10);
  assert.equal(train(v, "t1").seg.to, stopsOf(six(IDLE), "t1").yard);
  assert.equal(train(v, "t1").frame, "lit");
  const end = w.trains.get("t1").seg;
  v = step(w, { width: W, agents: six(IDLE) }, end.t0 + end.dur);
  assert.equal(train(v, "t1").frame, "dark");
  assert.equal(v.nextWake, null);
});

test("a new agent rolls in from off screen; a removed one leaves and is deleted", () => {
  const w = createWorld();
  step(w, { width: W, agents: six(IDLE).slice(0, 5) }, 0);
  const a = six(IDLE);
  let v = step(w, { width: W, agents: a }, 1000);
  const st = stopsOf(a, "t6");
  assert.equal(train(v, "t6").seg.from, st.off);
  assert.equal(train(v, "t6").seg.to, st.yard);
  v = step(w, { width: W, agents: a.slice(0, 5) }, 2000);
  const t = w.trains.get("t6");
  assert.equal(t.leaving, true);
  assert.equal(t.seg.to, st.off);
  v = step(w, { width: W, agents: a.slice(0, 5) }, t.seg.t0 + t.seg.dur);
  assert.equal(train(v, "t6"), undefined);
  assert.equal(w.trains.has("t6"), false);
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
  assert.equal(step(createWorld(), { width: W, agents: six(["working", ...IDLE.slice(1)]) }, 0).coconut, "sit");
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
