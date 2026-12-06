import { test } from "node:test";
import assert from "node:assert/strict";
import { slots, stops, room } from "../mods/herdr-sfmta/layout.js";

const six = Array.from({ length: 6 }, (_, i) => ({
  address: `t${i + 1}`, line: Math.floor(i / 2), half: i % 2, rank: 0,
}));

test("six placed trains fill both halves of each line", () => {
  const s = slots(six);
  assert.deepEqual([...s.values()].map((v) => [v.line, v.half, v.depth, v.count]),
    [[0, 0, 0, 1], [0, 1, 0, 1], [1, 0, 0, 1], [1, 1, 0, 1], [2, 0, 0, 1], [2, 1, 0, 1]]);
});

test("rank orders blocks outward from the station, preserving input order on ties", () => {
  const s = slots([
    { address: "a", line: 0, half: 0, rank: 1 },
    { address: "b", line: 0, half: 0, rank: 0 },
  ]);
  assert.deepEqual(s.get("b"), { line: 0, half: 0, depth: 0, count: 2 });
  assert.deepEqual(s.get("a"), { line: 0, half: 0, depth: 1, count: 2 });
  const tied = slots(six.slice(0, 2).map((a) => ({ ...a, half: 0 })));
  assert.equal(tied.get("t1").depth, 0);
  assert.equal(tied.get("t2").depth, 1);
});

test("room reserves the station gap and yard inset in the inner block", () => {
  assert.equal(room(1146, { half: 0, depth: 0, count: 1 }, 8), 573 - 28 - 4);
});

test("room reserves yard insets on both ends of an outer block", () => {
  assert.equal(room(1146, { half: 0, depth: 1, count: 2 }, 8), 286.5 - 4 - 4);
});

test("both halves read left to right and stay ordered", () => {
  const W = 1146, len = 110;
  const west = stops(W, { half: 0, depth: 0, count: 1 }, len, 8);
  const east = stops(W, { half: 1, depth: 0, count: 1 }, len, 8);
  assert.ok(west.yard <= west.signal && west.signal < west.station && west.station + len < W / 2);
  assert.ok(W / 2 < east.station && east.station <= east.signal && east.signal < east.yard && east.yard + len <= W);
  for (const s of [west, east]) {
    assert.equal(s.signal + len, s.mast - 2); // the nose stops just short of the mast
    assert.ok(s.enter + len < 0 && s.exit >= W);
  }
  assert.equal(east.mast, W - west.mast - 1);
  assert.equal(east.station - W / 2, W / 2 - (west.station + len)); // the same gap either side of the clock tower
});

test("a short block clamps the signal stop to the block's first stop", () => {
  const s = stops(400, { half: 1, depth: 0, count: 1 }, 110, 8);
  assert.equal(s.signal, s.station);
});
