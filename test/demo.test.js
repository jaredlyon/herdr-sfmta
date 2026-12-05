import { test } from "node:test";
import assert from "node:assert/strict";
import { CYCLE, demoSnapshot, demoNextChange } from "../mods/herdr-sfmta/demo.js";
import { createWorld, step } from "../mods/herdr-sfmta/world.js";

test("one cycle plays every status, and the next change is always ahead", () => {
  const seen = new Set();
  for (let ms = 0; ms < CYCLE; ms += 1000) {
    for (const a of demoSnapshot(ms).agents) seen.add(a.status);
    assert.ok(demoNextChange(ms) > ms);
  }
  assert.deepEqual([...seen].sort(), ["blocked", "done", "idle", "working"]);
});

test("the still demo is all idle on a clear day", () => {
  const s = demoSnapshot(50_000, 0, true);
  assert.ok(s.agents.every((a) => a.status === "idle" && a.since === null));
  assert.equal(s.phase, "day");
  assert.equal(s.weather.rain, 0);
});

test("two cycles throw a party and FOG leaves and comes back", () => {
  const w = createWorld({ gap: [2000, 5000] }); // the demo's short gaps (main.js)
  let ms = 0, party = false, left = false, back = false;
  while (ms < 2 * CYCLE) {
    const v = step(w, { width: 1146, agents: demoSnapshot(ms).agents }, ms);
    party ||= v.party;
    const fog = v.trains.find((t) => t.address === "t6"), here = demoSnapshot(ms).agents.some((a) => a.address === "t6");
    if (!here && (!fog || w.trains.get("t6").leaving)) left = true; // gone at once if it was waiting off screen, else driving off
    if (left && here && fog) back = true;
    ms = Math.min(demoNextChange(ms), v.nextWake ?? Infinity);
  }
  assert.ok(party, "party");
  assert.ok(left && back, "FOG left and came back");
});
