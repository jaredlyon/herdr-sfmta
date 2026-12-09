import { test } from "node:test";
import assert from "node:assert/strict";
import { SCENE, SPRITES } from "../mods/herdr-sfmta/art.gen.js";
import { hash, LIVERIES, liveryFor, carSheets } from "../mods/herdr-sfmta/livery.js";

const seed = "train-run";

test("hash uses unsigned 32-bit FNV-1a", () => {
  assert.equal(hash(""), 0x811c9dc5);
  assert.equal(hash("hello"), 0x4f9f2cab);
});

test("a run keeps its paint and every chosen livery has a sprite", () => {
  const first = liveryFor("fline", seed);
  assert.deepEqual(liveryFor("fline", seed), first);
  for (const [kind, list] of Object.entries(SCENE.liveries)) {
    for (const { name, sheet } of list) {
      assert.deepEqual(liveryFor(kind, seed, name), { name, sheet });
      assert.ok(SPRITES[`${sheet}.lit`], sheet);
    }
    for (let i = 0; i < 100; i++) {
      const chosen = liveryFor(kind, `run-${i}`);
      assert.ok(list.some(({ name, sheet }) => name === chosen.name && sheet === chosen.sheet));
    }
  }
  assert.deepEqual(LIVERIES.get("boat"), { kind: "fline", line: 1, half: 1, sheet: "fline-boat" });
});

test("only a pin belonging to the train's kind overrides its seeded paint", () => {
  assert.deepEqual(liveryFor("fline", seed, "boat"), { name: "boat", sheet: "fline-boat" });
  assert.deepEqual(liveryFor("cablecar", seed, "powell-blue"), { name: "powell-blue", sheet: "cable-powell-blue" });
  assert.deepEqual(liveryFor("fline", seed, "powell-blue"), liveryFor("fline", seed));
  assert.deepEqual(liveryFor("cablecar", seed, "boat"), liveryFor("cablecar", seed));
  assert.deepEqual(liveryFor("fline", seed, "unknown"), liveryFor("fline", seed));
  assert.equal(liveryFor("muni-red", seed), null);
  assert.equal(liveryFor("muni-red", seed, "boat"), null);
  assert.deepEqual(liveryFor("bart-new", seed, "barty"), { name: "barty", sheet: "bart-barty" });
});

test("twenty thousand runs follow the historic fleet weights", () => {
  const runs = 20000;
  for (const [kind, list] of Object.entries(SCENE.liveries)) {
    const counts = new Map(list.map(({ name }) => [name, 0]));
    for (let i = 0; i < runs; i++) {
      const { name } = liveryFor(kind, "t" + i);
      counts.set(name, counts.get(name) + 1);
    }
    const total = list.reduce((sum, { weight }) => sum + weight, 0);
    for (const { name, weight, pcc } of list) {
      const share = counts.get(name) / runs;
      assert.ok(Math.abs(share - weight / total) < 0.012, `${name}: ${share}`);
      if (pcc) assert.ok(share >= 0.023 && share <= 0.037, `${name}: ${share}`);
    }
    if (kind === "fline") {
      const boats = (counts.get("boat") + counts.get("boat-red")) / runs;
      assert.ok(boats >= 0.005 && boats <= 0.016, `boats: ${boats}`);
    } else if (kind === "cablecar") {
      const california = (counts.get("california") + counts.get("california-green")) / runs;
      assert.ok(california >= 0.038 && california <= 0.062, `California: ${california}`);
    }
  }
});

test("streetcar helpers are distinct seeded PCC paints, never the lead paint", () => {
  const followers = carSheets("fline", "fline-boat", seed, 4);
  assert.equal(followers.length, 4);
  assert.equal(new Set(followers).size, 4);
  assert.deepEqual(carSheets("fline", "fline-boat", seed, 4), followers);
  const pcc = SCENE.liveries.fline.filter((livery) => livery.pcc);
  assert.ok(followers.every((sheet) => pcc.some((livery) => livery.sheet === sheet)));
  const boston = carSheets("fline", "fline-boston", seed, 4);
  assert.equal(boston.length, 4);
  assert.ok(!boston.includes("fline-boston"));
  const cycle = carSheets("fline", "fline-boston", seed, 60);
  assert.equal(cycle.length, 60);
  assert.equal(new Set(cycle.slice(0, 29)).size, 29);
  assert.deepEqual(cycle.slice(29, 58), cycle.slice(0, 29));
});

test("cable trailers and BART middle cars match the lead, while other trains keep their middle cars", () => {
  assert.deepEqual(carSheets("cablecar", "cable-powell-blue", seed, 2), [
    "cable-trailer-powell-blue", "cable-trailer-powell-blue",
  ]);
  assert.deepEqual(carSheets("cablecar", "unknown", seed, 2), ["cable-trailer", "cable-trailer"]);
  assert.deepEqual(carSheets("bart-new", "bart-new", seed, 3), ["bart-new-car", "bart-new-car", "bart-new-car"]);
  assert.deepEqual(carSheets("bart-new", "bart-barty", seed, 2), ["bart-barty-car", "bart-barty-car"]);
  assert.deepEqual(carSheets("muni-red", "muni-red", seed, 2), ["muni-red-car", "muni-red-car"]);
  assert.deepEqual(carSheets("unknown", "unknown", seed, 3), []);
  for (const kind of ["fline", "cablecar", "bart-new", "unknown"]) {
    assert.deepEqual(carSheets(kind, "unknown", seed, 0), []);
  }
});
