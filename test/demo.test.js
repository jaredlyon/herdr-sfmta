import { test } from "node:test";
import assert from "node:assert/strict";
import { CYCLE, demoSnapshot, demoNextChange } from "../mods/herdr-sfmta/demo.js";
import { createWorld, step } from "../mods/herdr-sfmta/world.js";
import { assign } from "../mods/herdr-sfmta/placement.js";

test("one cycle plays every status, and the next change is always ahead", () => {
  const seen = new Set();
  for (let ms = 0; ms < CYCLE; ms += 1000) {
    for (const a of demoSnapshot(ms).agents) seen.add(a.status);
    assert.ok(demoNextChange(ms) > ms);
  }
  assert.deepEqual([...seen].sort(), ["blocked", "done", "idle", "working"]);
});

test("the still demo is all idle on a clear day", () => {
  const s = demoSnapshot(50_000, 0, "still");
  assert.equal(s.agents.length, 6);
  assert.ok(s.agents.every((a) => a.helpers === 0));
  assert.ok(s.agents.every((a) => a.status === "idle" && a.since === null));
  assert.equal(s.phase, "day");
  assert.equal(s.weather.rain, 0);
});

test("two cycles throw a party and PRESIDIO leaves and comes back", () => {
  const w = createWorld({ gap: [2000, 5000] }); // the demo's short gaps (main.js)
  let ms = 0, party = false, left = false, back = false;
  let memory = {};
  while (ms < 2 * CYCLE) {
    const snap = demoSnapshot(ms);
    const placed = assign(snap.agents, { levels: "spread", pins: [] }, memory);
    memory = placed.memory;
    const agents = snap.agents.map((a, i) => ({ ...a, ...placed.placed[i], livery: a.livery }));
    const v = step(w, { width: 1146, levels: "spread", agents }, ms);
    party ||= v.party;
    const presidio = v.trains.find((t) => t.address === "t6"), here = snap.agents.some((a) => a.address === "t6");
    if (!here && (!presidio || w.trains.get("t6").leaving)) left = true; // gone at once if it was waiting off screen, else driving off
    if (left && here && presidio) back = true;
    ms = Math.min(demoNextChange(ms), v.nextWake ?? Infinity);
  }
  assert.ok(party, "party");
  assert.ok(left && back, "PRESIDIO left and came back");
});

test("the live demo scripts helpers and new arrivals, resetting each cycle", () => {
  const t0 = 10_000;
  const snap = demoSnapshot(50_000, t0);
  assert.equal(snap.agents.find((a) => a.name === "MISSION").helpers, 2);
  assert.equal(snap.agents.find((a) => a.name === "SUNSET").helpers, 1);
  assert.equal(snap.agents.find((a) => a.name === "HAIGHT").helpers, 2);
  assert.equal(snap.agents.find((a) => a.name === "MISSION").since, t0 + 40_000);
  assert.equal(demoNextChange(24_000), 25_000);
  assert.equal(demoNextChange(34_000), 35_000);
  assert.equal(demoNextChange(44_000), 45_000);
  assert.equal(demoSnapshot(34_999).agents.some((a) => a.address === "t7"), false);
  assert.equal(demoSnapshot(35_000).agents.some((a) => a.address === "t7"), true);
  assert.equal(demoSnapshot(44_999).agents.some((a) => a.address === "t8"), false);
  assert.equal(demoSnapshot(45_000).agents.some((a) => a.address === "t8"), true);
  assert.equal(demoSnapshot(85_000).agents.find((a) => a.address === "t1").helpers, 0);
  const next = demoSnapshot(CYCLE, t0);
  assert.equal(next.agents.length, 6);
  assert.equal(next.agents.find((a) => a.address === "t1").helpers, 0);
  assert.equal(next.agents.find((a) => a.address === "t5").since, t0 + CYCLE);
});

test("the busy demo has twelve trains with fixed statuses and helper counts", () => {
  const snap = demoSnapshot(50_000, 1234, "busy");
  assert.deepEqual(snap.agents.map((a) => a.name), ["MISSION", "CASTRO", "SUNSET", "HAIGHT", "MARINA", "PRESIDIO", "RICHMOND", "DOGPATCH", "NOPA", "BAYVIEW", "EXCELSIOR", "GLENPARK"]);
  assert.deepEqual(snap.agents.map((a) => a.status), ["working", "working", "blocked", "working", "done", "working", "idle", "working", "idle", "working", "done", "idle"]);
  assert.deepEqual(snap.agents.map((a) => a.helpers), [2, 0, 1, 0, 0, 3, 0, 0, 0, 0, 0, 0]);
  for (const a of snap.agents) assert.equal(a.since, ["blocked", "done"].includes(a.status) ? 1234 : null);
  assert.equal(snap.phase, "day");
  assert.equal(snap.weather.rain, 0);
});

test("every demo mode carries stable seeds and the named street liveries", () => {
  for (const mode of [true, "still", "busy"]) {
    const snap = demoSnapshot(50_000, 0, mode);
    for (const a of snap.agents) {
      assert.equal(a.seed, a.address);
      assert.equal(a.livery, a.address === "t3" ? "powell" : a.address === "t4" ? "boat" : null);
    }
    const placed = assign(snap.agents, { levels: "spread", pins: [] }).placed;
    const agents = snap.agents.map((a, i) => ({ ...a, ...placed[i], livery: a.livery }));
    const view = step(createWorld(), { width: 1146, agents }, 0);
    assert.equal(view.trains.find((t) => t.address === "t3").sheet, "cablecar");
    assert.equal(view.trains.find((t) => t.address === "t4").sheet, "fline-boat");
  }
});
