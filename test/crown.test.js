import { test } from "node:test";
import assert from "node:assert/strict";
import { crown, nightOf } from "../mods/herdr-sfmta/crown.js";
import { SCENE } from "../mods/herdr-sfmta/art.gen.js";

const { rows } = SCENE.crown;
const colors = (frames) => new Set(frames.flat().map((r) => r.color));

test("a night runs from noon to noon", () => {
  const n = nightOf(new Date(2026, 11, 4, 20, 0));
  assert.equal(nightOf(new Date(2026, 11, 4, 12, 1)), n);
  assert.equal(nightOf(new Date(2026, 11, 5, 11, 59)), n);
  assert.equal(nightOf(new Date(2026, 11, 5, 12, 1)), n + 1);
});

test("every frame covers every crown cell exactly once", () => {
  for (let night = 20000; night < 20060; night++) {
    for (const frame of crown(night, rows)) {
      rows.forEach(([left, wide], row) => {
        const runs = frame.filter((r) => r.row === row);
        assert.deepEqual(runs.flatMap((r) => Array.from({ length: r.cells }, (_, i) => r.cell + i)), Array.from({ length: wide }, (_, i) => left + i));
      });
      for (const r of frame) assert.match(r.color, /^#[0-9a-f]{6}$/);
    }
  }
});

test("holiday nights use the holiday's colours; Pride and New Year's Eve pin their piece", () => {
  const xmas = crown(nightOf(new Date(2026, 11, 25, 20, 0)), rows);
  assert.ok([...colors(xmas)].every((c) => ["#d23a3a", "#2f9e55", "#f2f0ea", "#fff6e0"].includes(c)));
  const pride = crown(nightOf(new Date(2027, 5, 12, 20, 0)), rows);
  assert.equal(pride.length, 6); // the rainbow climbing the rows
  assert.equal(colors(pride).size, 6);
  assert.ok(pride[0].every((r) => r.cells === rows[r.row][1]), "each row is one colour");
  assert.equal(crown(nightOf(new Date(2026, 11, 31, 20, 0)), rows).length, 8);
});

test("ordinary nights differ from each other and the lights move", () => {
  const a = crown(nightOf(new Date(2026, 8, 10, 20, 0)), rows), b = crown(nightOf(new Date(2026, 8, 11, 20, 0)), rows);
  assert.notDeepEqual(a, b);
  for (const frames of [a, b]) assert.notDeepEqual(frames[0], frames[1]);
});
