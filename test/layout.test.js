import { test } from "node:test";
import assert from "node:assert/strict";
import { slots, stops } from "../mods/herdr-sfmta/layout.js";

const six = [["a", "x"], ["b", "x"], ["c", "y"], ["d", "y"], ["e", "z"], ["f", "z"]].map(([address, tab]) => ({ address, tab }));

test("six agents on three tabs fill both halves of each line", () => {
  const s = slots(six);
  assert.deepEqual([...s.values()].map((v) => [v.line, v.half, v.depth, v.count]),
    [[0, 0, 0, 1], [0, 1, 0, 1], [1, 0, 0, 1], [1, 1, 0, 1], [2, 0, 0, 1], [2, 1, 0, 1]]);
});

test("a third agent on a tab gets a second west block; a fourth tab shares the subway", () => {
  const s = slots([...six, { address: "g", tab: "x" }, { address: "h", tab: "w" }]);
  assert.deepEqual(s.get("g"), { line: 0, half: 0, depth: 1, count: 2 });
  assert.equal(s.get("a").count, 2);
  assert.equal(s.get("h").line, 2);
});

test("east stops mirror west stops and stay ordered", () => {
  const W = 1146, len = 110;
  const west = stops(W, { half: 0, depth: 0, count: 1 }, len, 8);
  const east = stops(W, { half: 1, depth: 0, count: 1 }, len, 8);
  for (const k of ["yard", "signal", "station"]) assert.equal(east[k], W - west[k] - len);
  assert.equal(east.mast, W - west.mast - 1);
  assert.ok(west.yard <= west.signal && west.signal < west.station);
  assert.ok(west.off + len < 0 && east.off >= W);
});
