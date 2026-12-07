import { test } from "node:test";
import assert from "node:assert/strict";
import { assign, cleanPins, countHelpers } from "../mods/herdr-sfmta/placement.js";

const names = ["MISSION", "CASTRO", "SUNSET", "HAIGHT", "MARINA", "PRESIDIO", "RICHMOND", "DOGPATCH", "NOPA", "BAYVIEW"];
const agent = (i, extra = {}) => ({
  address: `t${i + 1}`, spaceIndex: 0, spaceName: "work", tabIndex: 1, tabName: "Docs", seat: i,
  program: "omp", programName: "Oh My Pi", name: names[i % names.length], ...extra,
});
const ten = Array.from({ length: 10 }, (_, i) => agent(i));
const opts = (levels = "spread", pins = []) => ({ levels, pins });
const positions = (placed) => placed.map((a) => [a.line, a.half, a.rank]);

test("Spread out fills six spots then the next block without a train cap", () => {
  const { placed } = assign(ten, opts());
  assert.deepEqual(positions(placed), [
    [0, 0, 0], [0, 1, 0], [1, 0, 0], [1, 1, 0], [2, 0, 0], [2, 1, 0],
    [0, 0, 1], [0, 1, 1], [1, 0, 1], [1, 1, 1],
  ]);
  assert.ok(placed.every((a) => a.livery === null));
  assert.ok(placed.every((a) => !a.pinned));
});

test("exiting trains leave other places unchanged and a newcomer fills the hole", () => {
  const first = assign(ten.slice(0, 6), opts());
  const remaining = ten.slice(0, 6).filter((a) => a.address !== "t3");
  const second = assign(remaining, opts(), first.memory);
  assert.deepEqual(second.placed, first.placed.filter((a) => a.address !== "t3"));
  const third = assign([...remaining, ten[6]], opts(), second.memory);
  assert.deepEqual(positions(third.placed).at(-1), [1, 0, 0]);
});

test("JSON memory preserves alive hidden trains without reserving their seats", () => {
  const first = assign(ten.slice(0, 3), opts());
  const stored = JSON.parse(JSON.stringify(first.memory));
  const alive = new Set(["t1", "t2", "t4"]);
  const hidden = assign([ten[1], ten[3]], opts(), stored, alive);
  assert.deepEqual(hidden.memory.t1, stored.t1);
  assert.equal(Object.hasOwn(hidden.memory, "t3"), false);
  assert.deepEqual(positions(hidden.placed), [[0, 1, 0], [0, 0, 0]]);
  const returned = assign(ten.slice(0, 2), opts(), hidden.memory, new Set(["t1", "t2"]));
  assert.deepEqual(returned.placed, first.placed.slice(0, 2));
  assert.equal(Object.hasOwn(returned.memory, "t4"), false);
  assert.deepEqual(stored, first.memory);
});

test("By tab wraps after three tabs and respects a lone second pane", () => {
  const agents = Array.from({ length: 4 }, (_, i) => agent(i, { tabIndex: i + 1, seat: i === 0 ? 1 : 0 }));
  const { placed, memory } = assign(agents, opts("tab"), { t1: { tag: "spread", line: 2, seat: 0 } });
  assert.deepEqual(positions(placed), [[0, 1, 1000], [1, 0, 1001], [2, 0, 1002], [0, 0, 1003]]);
  assert.ok(placed.every((a) => a.livery === null));
  assert.deepEqual(memory, {});
});

test("By space wraps after three spaces and keeps the second train east after an exit", () => {
  const agents = Array.from({ length: 4 }, (_, i) => agent(i, { spaceIndex: i }));
  const first = assign([...agents, agent(4)], opts("space"));
  assert.deepEqual(positions(first.placed), [[0, 0, 0], [1, 0, 0], [2, 0, 0], [0, 1, 0], [0, 0, 1]]);
  const pair = assign([agent(0), agent(1)], opts("space"));
  assert.deepEqual(positions(pair.placed), [[0, 0, 0], [0, 1, 0]]);
  assert.deepEqual(positions(assign([agent(1)], opts("space"), pair.memory).placed), [[0, 1, 0]]);
});

test("By program sorts unique lower-case program keys", () => {
  const { placed } = assign([agent(0), agent(1, { program: "CLAUDE" }), agent(2, { program: "codex" }), agent(3, { program: "claude" })], opts("program"));
  assert.deepEqual(positions(placed), [[2, 0, 0], [0, 0, 0], [1, 0, 0], [0, 1, 0]]);
});

test("pins use the first match, optional sides, tab numbers and trimmed case-insensitive names", () => {
  const { pins } = cleanPins([
    { level: "subway", side: "east", space: " WORK ", program: " oh my pi ", name: " mission " },
    { level: "elevated", side: "west", name: "MISSION" },
    { level: "street", tab: 2 },
    { level: "street", tab: " docs " },
  ]);
  const agents = [agent(0), agent(1, { tabIndex: 2, tabName: "Other" }), agent(2), agent(3, { tabName: "Build" })];
  const { placed, memory } = assign(agents, opts("spread", pins), { t1: { tag: "spread", line: 0, seat: 0 } });
  assert.deepEqual(positions(placed), [[2, 1, 1000], [1, 0, 0], [1, 1, 0], [0, 0, 0]]);
  assert.deepEqual(placed.map((a) => a.pinned), [true, true, true, false]);
  assert.ok(placed.every((a) => a.livery === null));
  assert.equal(Object.hasOwn(memory, "t1"), false);
  assert.deepEqual(memory.t2, { tag: "pin", line: 1, seat: 0 });
  assert.deepEqual(memory.t3, { tag: "pin", line: 1, seat: 1 });
  const kept = assign([agents[2]], opts("spread", pins), memory);
  assert.deepEqual(positions(kept.placed), [[1, 1, 0]]);
});

test("cleanPins drops invalid pins and handles non-array input", () => {
  const good = [{ level: "elevated", space: "work" }, { level: "street", tab: 2 }, { level: "subway", program: "omp" }, { level: "street", name: "MISSION", side: "west" }];
  const bad = [{ name: "MISSION" }, { level: "roof", tab: 1 }, { level: "street" }, { level: "street", name: "MISSION", side: "north" }, null, [], 4, { level: "street", tab: 0 }, { level: "street", tab: 1.5 }];
  assert.deepEqual(cleanPins([...good, ...bad]), { pins: good, dropped: bad.length });
  for (const raw of [undefined, null, {}, "pins"]) assert.deepEqual(cleanPins(raw), { pins: [], dropped: 0 });
});

test("livery pins infer their fixed street side and preserve the selected paint", () => {
  const liveries = new Map([["boat", { line: 1, half: 1 }], ["powell-blue", { line: 1, half: 0 }]]);
  const raw = [
    { name: "docs", livery: " BOAT " },
    { name: "x", livery: "powell-blue" },
    { name: "same", level: "street", side: "east", livery: "boat" },
  ];
  const { pins, dropped } = cleanPins(raw, liveries);
  assert.equal(dropped, 0);
  assert.deepEqual(pins, [
    { name: "docs", level: "street", side: "east", livery: "boat" },
    { name: "x", level: "street", side: "west", livery: "powell-blue" },
    { name: "same", level: "street", side: "east", livery: "boat" },
  ]);
  assert.equal(raw[0].livery, " BOAT ");
  assert.equal(raw[0].level, undefined);
  const { placed, memory } = assign([
    agent(0, { name: "docs" }), agent(1, { name: "x" }), agent(2),
  ], opts("spread", pins));
  assert.deepEqual(positions(placed), [[1, 1, 1000], [1, 0, 1001], [0, 0, 0]]);
  assert.deepEqual(placed.map((a) => a.livery), ["boat", "powell-blue", null]);
  assert.deepEqual(placed.map((a) => a.pinned), [true, true, false]);
  assert.equal(Object.hasOwn(memory, "t1"), false);
  assert.equal(Object.hasOwn(memory, "t2"), false);
});

test("livery pins reject unknown paint, conflicting places and missing matchers", () => {
  const liveries = new Map([["boat", { line: 1, half: 1 }]]);
  const bad = [
    { name: "x", level: "subway", livery: "boat" },
    { name: "x", side: "west", livery: "boat" },
    { name: "x", livery: "nope" },
    { livery: "boat" },
    { name: "x", livery: null },
    { name: "x", livery: 2 },
    { name: "x", livery: "" },
  ];
  assert.deepEqual(cleanPins(bad, liveries), { pins: [], dropped: bad.length });
  assert.deepEqual(cleanPins([{ name: "x", livery: "boat" }]), { pins: [], dropped: 1 });
});

test("live helpers ride their nearest train, including remote unprefixed parents", () => {
  const trains = new Set(["t1", "t4", "box/t9", "t20"]);
  const counts = countHelpers(trains, [
    { address: "t1", state: "live" },
    { address: "t2", parent: "t1", state: "live" },
    { address: "t3", parent: "t2", state: "live" },
    { address: "t4", parent: "t1", state: "live" },
    { address: "t5", parent: "t4", state: "live" },
    { address: "t6", parent: "t1", state: "finished" },
    { address: "box/t12", parent: "t9", state: "live" },
    { address: "t7", parent: "t1" },
    { address: "t8", state: "live" },
  ]);
  assert.deepEqual(counts, new Map([["t1", 2], ["t4", 1], ["box/t9", 1], ["t20", 0]]));
});

test("remembered seats are reserved before earlier newcomers and collisions go to the first holder", () => {
  const first = assign(ten.slice(0, 2), opts());
  const reordered = assign([ten[2], ten[1], ten[0]], opts(), first.memory);
  assert.deepEqual(positions(reordered.placed), [[1, 0, 0], [0, 1, 0], [0, 0, 0]]);
  const collision = { t1: { tag: "spread", line: 0, seat: 0 }, t2: { tag: "spread", line: 0, seat: 0 } };
  assert.deepEqual(positions(assign(ten.slice(0, 2), opts(), collision).placed), [[0, 0, 0], [0, 1, 0]]);
});

test("changing a sticky rule or its requested line reallocates only affected trains", () => {
  const first = assign(ten.slice(0, 3), opts());
  const bySpace = assign(ten.slice(0, 3), opts("space"), first.memory);
  assert.deepEqual(positions(bySpace.placed), [[0, 0, 0], [0, 1, 0], [0, 0, 1]]);
  const moved = assign([agent(0, { spaceIndex: 1 }), ten[1], ten[2]], opts("space"), bySpace.memory);
  assert.deepEqual(positions(moved.placed), [[1, 0, 0], [0, 1, 0], [0, 0, 1]]);
});

test("pinned programs do not shift the unpinned program lines", () => {
  const agents = [agent(0, { program: "aaa" }), agent(1, { program: "codex" })];
  const pins = [{ level: "subway", side: "east", name: "MISSION" }];
  assert.deepEqual(positions(assign(agents, opts("program", pins)).placed), [[2, 1, 1000], [0, 0, 0]]);
});

test("empty input drops dead memory and unknown placement rules spread out", () => {
  const saved = { t1: { tag: "spread", line: 0, seat: 0 }, t2: { tag: "spread", line: 0, seat: 1 } };
  assert.deepEqual(assign([], opts(), saved), { placed: [], memory: {} });
  assert.deepEqual(assign([], opts(), saved, new Set(["t1"])), { placed: [], memory: { t1: saved.t1 } });
  assert.deepEqual(assign(ten, opts("unknown")), assign(ten, opts()));
});

test("helper traversal stops at missing records, cycles and sixteen ancestors", () => {
  const chain = Array.from({ length: 17 }, (_, i) => ({ address: `h${i + 1}`, parent: i === 0 ? "t1" : `h${i}`, state: i >= 15 ? "live" : "finished" }));
  const counts = countHelpers(new Set(["t1"]), [
    { address: "missing", parent: "absent", state: "live" },
    { address: "cycle1", parent: "cycle2", state: "live" },
    { address: "cycle2", parent: "cycle1", state: "live" },
    ...chain,
  ]);
  assert.equal(counts.get("t1"), 1);
});
