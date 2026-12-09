import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createWorld } from "../mods/herdr-sfmta/world.js";
import { viewport, slots, stops, room } from "../mods/herdr-sfmta/layout.js";

const six = Array.from({ length: 6 }, (_, i) => ({
  address: `t${i + 1}`, line: Math.floor(i / 2), half: i % 2, rank: 0,
}));

test("automatic sizing preserves crisp Mac-like and Windows-like scaling", () => {
  const size = { width: 1000, height: 250 };
  assert.deepEqual(viewport(size, 0.9, 2), { P: 3 / 1.8, W: 600, H: 150 });
  assert.deepEqual(viewport(size, 1, 1.5), { P: 2, W: 500, H: 125 });
  assert.deepEqual(viewport(size, 1, 1), { P: 2, W: 500, H: 125 });
});

test("automatic sizing keeps its rounding tolerance and minimum physical pixel", () => {
  assert.deepEqual(viewport({ width: 1000, height: 249 }, 1, 1),
    { P: 2, W: 500, H: 124 });
  assert.deepEqual(viewport({ width: 1000, height: 247 }, 1, 1),
    { P: 1, W: 1000, H: 247 });
  assert.deepEqual(viewport({ width: 1000, height: 30 }, 0.9, 2),
    { P: 1 / 1.8, W: 1800, H: 54 });
});

test("fit sizing fills exactly the authored height even at awkward fractions", () => {
  assert.deepEqual(viewport({ width: 1000, height: 250 }, 0.9, 2, "fit"),
    { P: 2, W: 500, H: 125 });
  for (const height of [1.1, 83.3, 249.7, 333.333]) {
    const P = height / 125;
    const expected = { P, W: Math.floor(987.25 / P), H: 125 };
    assert.deepEqual(viewport({ width: 987.25, height }, 0.9, 2, "fit"), expected);
    assert.deepEqual(viewport({ width: 987.25, height }, 1.1, 1.5, "fit"), expected);
  }
});

test("all six fixed sizes preserve screen pixels per art pixel across zoom and DPI", () => {
  const size = { width: 1000, height: 250 };
  const widths = [1800, 900, 600, 450, 360, 300], heights = [450, 225, 150, 112, 90, 75];
  for (let k = 1; k <= 6; k++) {
    assert.deepEqual(viewport(size, 0.9, 2, "fixed", String(k)),
      { P: k / 1.8, W: widths[k - 1], H: heights[k - 1] });
    for (const [zoom, ds] of [[0.9, 2], [1, 1.5], [1.1, 1.25]]) {
      const { P, W, H } = viewport(size, zoom, ds, "fixed", String(k));
      assert.ok(Math.abs(P * zoom * ds - k) < 1e-12);
      assert.ok(W * P <= size.width && (W + 1) * P > size.width);
      assert.ok(H * P <= size.height && (H + 1) * P > size.height);
    }
  }
  assert.deepEqual(viewport(size, 0.9, 2, "fixed"),
    { P: 3 / 1.8, W: 600, H: 150 });
});

test("fixed pixel size is ignored in automatic and fit modes", () => {
  const size = { width: 1000, height: 250 };
  for (const mode of ["auto", "fit"]) {
    const expected = viewport(size, 0.9, 2, mode);
    for (const pixels of ["1", "2", "3", "4", "5", "6"]) {
      assert.deepEqual(viewport(size, 0.9, 2, mode, pixels), expected);
    }
  }
});

test("resizing changes visible art dimensions without changing fixed pixel size", () => {
  assert.deepEqual(viewport({ width: 500, height: 500 }, 0.9, 2, "fixed", "2"),
    { P: 2 / 1.8, W: 450, H: 450 });
  assert.deepEqual(viewport({ width: 500, height: 500 }, 0.9, 2, "fit"),
    { P: 4, W: 125, H: 125 });
  assert.deepEqual(viewport({ width: 500, height: 500 }, 0.9, 2),
    { P: 7 / 1.8, W: 128, H: 128 });
});

test("tiny positive viewports remain finite in every sizing mode", () => {
  for (const mode of ["auto", "fit", "fixed"]) {
    const { P, W, H } = viewport({ width: 0.01, height: 0.01 }, 0.9, 2, mode, "6");
    assert.ok(Number.isFinite(P) && P > 0);
    assert.ok(Number.isInteger(W) && W >= 0);
    assert.ok(Number.isInteger(H) && H >= 0);
    assert.equal(H, mode === "fit" ? 125 : 0);
  }
});

test("live scene options resize rendering without waiting for another layout event", async () => {
  const moduleURL = (source) => `data:text/javascript,${encodeURIComponent(source)}`;
  const hostURL = moduleURL(`
    let options = {};
    export function configure(value) { options = value; }
    export function layoutOptions() { return options; }
    export function settings() { return { zoom: 0.9 }; }
    export function window() { return { platform: "macos" }; }
    export function setAgentOrder() {}
    export const agents = null, panes = null, spaces = null, terminals = null,
      props = null, run = null, readTextFile = null, appHome = null,
      playSound = null, checking = null;
  `);
  const gpuiURL = moduleURL(`
    export class View {}
    export function div() {
      return {
        id() { return this; }, size_full() { return this; },
        relative() { return this; }, overflow_hidden() { return this; },
        on_size_change(fn) { this.resize = fn; return this; },
        bg() { return this; },
        children(value) { this.content = value; return this; }
      };
    }
  `);
  const mainURL = new URL("../mods/herdr-sfmta/main.js", import.meta.url);
  const source = (await readFile(mainURL, "utf8"))
    .replaceAll('"gpui-kit"', JSON.stringify(gpuiURL))
    .replaceAll('"herdr"', JSON.stringify(hostURL))
    .replace('"./draw.js"', JSON.stringify(moduleURL("export function scene(v, o) { return o; }")))
    .replace(/"(\.\/[^"]+)"/g, (_, path) => JSON.stringify(new URL(path, mainURL).href));
  const { default: SFMTA } = await import(moduleURL(source));
  const { configure } = await import(hostURL);
  const view = new SFMTA();
  Object.assign(view, {
    size: null, zoom: 1, world: createWorld(), drawn: new Set(),
    snapshot: () => ({ agents: [] }),
  });
  const cx = { notify() {}, timer: { after() { return { cancel() {} }; } } };
  const first = view.render(cx);
  assert.equal(first.content, undefined);
  first.resize({ width: 900, height: 225 }, cx);
  const dimensions = () => {
    const { P, W, H } = view.render(cx).content;
    return { P, W, H };
  };
  assert.deepEqual(dimensions(), { P: 3 / 1.8, W: 600, H: 150 });
  configure({ scene_scale: "fixed", pixel_scale: "2" });
  assert.deepEqual(dimensions(), { P: 2 / 1.8, W: 900, H: 225 });
  configure({ scene_scale: "fixed" });
  assert.deepEqual(dimensions(), { P: 3 / 1.8, W: 600, H: 150 });
  configure({ scene_scale: "fit", pixel_scale: "6" });
  assert.deepEqual(dimensions(), { P: 2, W: 500, H: 125 });
  configure({});
  assert.deepEqual(dimensions(), { P: 3 / 1.8, W: 600, H: 150 });
});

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
