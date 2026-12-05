import { test } from "node:test";
import assert from "node:assert/strict";
import { slots, stops } from "../mods/herdr-sfmta/layout.js";

const six = [["a", "x"], ["b", "x"], ["c", "y"], ["d", "y"], ["e", "z"], ["f", "z"]].map(([address, tab]) => ({ address, tab }));

test("six agents on three tabs fill both halves of each line", () => {
  const s = slots(six);
  assert.deepEqual([...s.values()].map((v) => [v.line, v.half, v.depth, v.count]),
    [[0, 0, 0, 1], [0, 1, 0, 1], [1, 0, 0, 1], [1, 1, 0, 1], [2, 0, 0, 1], [2, 1, 0, 1]]);
});

test("an explicit line keeps a tab on its own line when earlier tabs are absent", () => {
  const s = slots([{ address: "e", tab: "z", line: 2, seat: 0 }, { address: "f", tab: "z", line: 2, seat: 1 }]);
  assert.deepEqual(s.get("e"), { line: 2, half: 0, depth: 0, count: 1 });
  assert.deepEqual(s.get("f"), { line: 2, half: 1, depth: 0, count: 1 });
});

test("a right-pane agent keeps the east half when the left pane has no agent", () => {
  const s = slots([{ address: "b", tab: "x", seat: 1 }, { address: "c", tab: "y", seat: 0 }, { address: "d", tab: "y", seat: 1 }]);
  assert.deepEqual(s.get("b"), { line: 0, half: 1, depth: 0, count: 1 });
  assert.deepEqual(s.get("c"), { line: 1, half: 0, depth: 0, count: 1 });
});

test("a third agent on a tab gets a second west block; a fourth tab shares the subway", () => {
  const s = slots([...six, { address: "g", tab: "x" }, { address: "h", tab: "w" }]);
  assert.deepEqual(s.get("g"), { line: 0, half: 0, depth: 1, count: 2 });
  assert.equal(s.get("a").count, 2);
  assert.equal(s.get("h").line, 2);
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
