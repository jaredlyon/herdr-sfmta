import { test } from "node:test";
import assert from "node:assert/strict";
import { SPRITES, SCENE } from "../mods/herdr-sfmta/art.gen.js";
import { flatten, loadScene } from "./render-host.js";

const scene = await loadScene(new URL("../mods/herdr-sfmta/draw.js", import.meta.url));
const W = 1200;
const clear = { cloud: 0, rain: 0, fog: 0, low: 0, smoke: 0, haze: 0, thunder: false, kind: "clear" };
function render(H, { weather = {}, phase = "night", light = {}, season = "none", party = false, P = 1.5 } = {}) {
  return flatten(scene({ trains: [], signals: [], signs: [null, null, null], board: { west: [], east: [] }, coconut: "sit", party }, {
    P, W, H, phase, weather: { ...clear, ...weather }, season, night: 20000,
    light: { sun: 0, moon: 0, nightFrac: 0.5, ...light }, clock: { h: 12, m: 0 }, ui: {},
  }), W, H, P);
}
const spriteKey = (row) => row.node.src?.split("/").at(-1).replace(/\.svg$/, "").replace(/\.(night|dawn|day|golden|dusk)$/, "");
const sprites = (rows, key) => rows.filter((row) => spriteKey(row) === key);
const visible = (row) => row.visible.right > row.visible.left && row.visible.bottom > row.visible.top;
const loops = (rows) => rows.flatMap((row) => row.node.loops.map((loop) => ({ row, ...loop })));
const coords = (rows) => rows.map(({ x, y, w, h, visible }) => [x, y, w, h, visible]);
function covers(rows, bottom) {
  assert.ok(rows.length > 0);
  assert.equal(Math.min(...rows.map((r) => r.visible.top)), 0);
  assert.equal(Math.max(...rows.map((r) => r.visible.bottom)), bottom);
  // Every horizontal slice at a tile boundary and its last row must cover the whole width.
  const ys = new Set([0, bottom - 0.5]);
  for (const row of rows) {
    if (row.y >= 0 && row.y < bottom) ys.add(row.y);
    if (row.y + row.h - 0.5 < bottom) ys.add(row.y + row.h - 0.5);
    assert.ok(row.visible.top >= 0 && row.visible.bottom <= bottom);
  }
  for (const y of ys) {
    const spans = rows.filter((r) => visible(r) && r.visible.top <= y && r.visible.bottom > y)
      .map((r) => [r.visible.left, r.visible.right]).sort((a, b) => a[0] - b[0]);
    let right = 0;
    for (const [left, end] of spans) { assert.ok(left <= right, `gap at ${right}, y=${y}`); right = Math.max(right, end); }
    assert.equal(right, W, `uncovered right edge at y=${y}`);
  }
}

const cases = [
  { H: 125, oy: 0, horizon: 50, rain: 87, splash: [37, 81], clouds: [4, 7, 2, 12, 1, 15] },
  { H: 150, oy: 25, horizon: 75, rain: 112, splash: [62, 106], clouds: [7, 12, 3, 20, 2, 25] },
  { H: 250, oy: 125, horizon: 175, rain: 212, splash: [162, 206], clouds: [17, 30, 9, 51, 4, 64] },
  { H: 100, oy: -25, horizon: 25, rain: 62, splash: [12, 56], clouds: [-21, -18, -23, -13, -24, -10] },
];
for (const c of cases) {
  test(`H${c.H}: stars fill and clip the sky with aligned twinkles and stable native loops`, () => {
    const rows = render(c.H, { weather: { cloud: 0.25 } });
    const steady = sprites(rows, "stars");
    covers(steady, c.horizon);
    for (const key of ["stars-tw.a", "stars-tw.b"]) {
      const twinkles = sprites(rows, key);
      assert.deepEqual(coords(twinkles), coords(steady));
      assert.ok(twinkles.every((r) => r.opacity === 0.75));
    }
    for (const row of steady) {
      const index = row.y / SPRITES.stars.h;
      const offset = (index * 73) % SPRITES.stars.w;
      assert.equal((row.x + offset) % SPRITES.stars.w, 0);
    }
    const twinkles = loops(rows).filter((l) => l.row.node.props.id?.startsWith("stars:"));
    assert.deepEqual(twinkles.map(({ property, from, to, period }) => [property, from, to, period]),
      [["opacity", 0.15, 1, 2600], ["opacity", 0.15, 1, 3700]]);
    assert.deepEqual(twinkles.map((l) => l.row.node.props.id),
      loops(render(c.H)).filter((l) => l.row.node.props.id?.startsWith("stars:")).map((l) => l.row.node.props.id));
  });

  test(`H${c.H}: horizon colors and scenery mounts stay authored`, () => {
    const rows = render(c.H, { weather: { fog: 0.4 }, season: "pride" });
    const bands = SCENE.sky.bands.night.map((color) => rows.find((r) => r.node.props.bg === color));
    assert.equal(bands[0].y, Math.min(0, c.oy));
    for (let i = 1; i < bands.length; i++) {
      assert.equal(bands[i].y, Math.floor(50 * i / bands.length) + c.oy);
      assert.equal(bands[i - 1].y + bands[i - 1].h, bands[i].y);
    }
    assert.equal(bands.at(-1).y + bands.at(-1).h, c.horizon);
    for (const [key, y] of [["salesforce", 0], ["ferry-tower", 0], ["goldengate", 5], ["baybridge", 7],
      ["baybridge-dim.a", 7], ["baybridge-dim.b", 7], ["fog", 14], ["fogfront", 13], ["pride-flag", 70],
      ["lamp", 67], ["dip-lamp", 68], ["viaduct", 40], ["street", 84], ["ground", 87], ["tunnel", 93]]) {
      const matches = sprites(rows, key);
      assert.ok(matches.length > 0, key);
      assert.ok(matches.every((r) => r.y === y + c.oy), key);
    }
    const crown = rows.filter((r) => r.node.props.id?.startsWith("crown:"));
    assert.ok(crown.length > 0);
    assert.ok(crown.every((r) => r.y === c.oy));
    assert.equal(rows.find((r) => r.node.props.id === "coconut").y, 62 + c.oy);
    const fog = sprites(rows, "fog")[0], wisps = sprites(rows, "fogfront")[0];
    assert.equal(fog.opacity, 0.4 * 1.1);
    assert.equal(wisps.opacity, 0.4 * 0.5);
    assert.deepEqual(loops(rows).filter((l) => l.property === "left").map((l) => l.period), [40000, 28000]);
  });

  test(`H${c.H}: rain and atmospheric overlays reach the top but keep subway dry`, () => {
    const rows = render(c.H, { weather: { cloud: 0.8, rain: 0.6, smoke: 0.4, haze: 0.5, fog: 0.3, thunder: true } });
    for (const ab of ["a", "b"]) {
      const rain = sprites(rows, `rain.${ab}`);
      covers(rain, c.rain);
      const splashes = sprites(rows, `splash.${ab}`);
      assert.deepEqual([...new Set(splashes.map((r) => r.y))], c.splash);
      assert.deepEqual([...new Set(splashes.map((r) => r.y + r.h))], [40 + c.oy, 84 + c.oy]);
      assert.ok([...rain, ...splashes].every((r) => r.visible.bottom <= c.rain));
    }
    const colors = [["#8a93a5", (0.8 - 0.5) * 0.6], ["#b5651d", 0.4 * 0.3], ["#d9c9a8", 0.5 * 0.25],
      ["#dfe6ee", 0.3 * 0.15], ["#1a1f33", 0.25], ["#ffffff", 1]];
    for (const [color, alpha] of colors) {
      const veil = rows.find((r) => r.node.props.bg === color);
      assert.deepEqual([veil.x, veil.y, veil.w, veil.h, veil.opacity], [0, 0, W, c.rain, alpha]);
    }
    const rainLoops = loops(rows).filter((l) => l.row.node.kids.some((kid) => kid.src?.includes("/rain.")));
    assert.deepEqual(rainLoops.map(({ property, from, to, period, easing }) => [property, from, to, period, easing]),
      [["opacity", -39, 42, 280, "linear"], ["opacity", 42, -39, 280, "linear"]]);
    const flash = loops(rows).find((l) => l.row.node.props.bg === "#ffffff");
    assert.deepEqual([flash.property, flash.from, flash.to, flash.period, flash.easing], ["opacity", 0, 0.45, 3800, "ease-in"]);
    assert.equal(rainLoops[0].row.opacity, Math.min(0.95, 0.55 + 0.4 * 0.6));
    assert.equal(sprites(rows, "sun").length + sprites(rows, "moon.0").length, 0);
  });

  test(`H${c.H}: low overcast fills headroom without repeating its scalloped edge`, () => {
    const rows = render(c.H, { weather: { low: 0.8 } });
    const cap = sprites(rows, "lowcloud-cap"), ceiling = sprites(rows, "lowcloud");
    if (c.oy > 0) covers(cap, c.oy);
    else assert.equal(cap.length, 0);
    assert.deepEqual([...new Set(ceiling.map((r) => r.y))], [c.oy]);
    assert.ok([...cap, ...ceiling].every((r) => r.opacity === 0.5));
    assert.ok([...cap, ...ceiling].every((r) => r.node.src.endsWith(".night.svg")));
  });

  test(`H${c.H}: only floating clouds and sky events use added headroom`, () => {
    const rows = render(c.H, { weather: { cloud: 1 }, season: "fleetweek", party: true });
    const clouds = rows.filter((r) => /^cloud\.[abc]$/.test(spriteKey(r)));
    assert.deepEqual(clouds.map((r) => r.y), c.clouds);
    assert.ok(clouds.every((r) => r.w === 46 && r.h === 12));
    const shift = c.oy - Math.round(Math.max(0, c.oy) / 2);
    for (const [key, y] of [["jets", 1], ["firework.red-a", -3], ["firework.red-b", -3], ["firework.gold-a", 3],
      ["firework.gold-b", 3], ["firework.blue-a", -6], ["firework.blue-b", -6]]) {
      assert.deepEqual(sprites(rows, key).map((r) => r.y), [y + shift]);
    }
    assert.equal(sprites(rows, "stars").length, 0);
    const winter = render(c.H, { season: "winter" });
    for (const key of ["stringlights.a", "stringlights.b"]) assert.ok(sprites(winter, key).every((r) => r.y === 50 + c.oy));
    assert.deepEqual(sprites(winter, "xmas-tree.a").map((r) => r.y), [59 + c.oy]);
  });
}

test("sun and moon use extra sky at transit but still cross at the authored horizon", () => {
  for (const { H, oy } of cases) {
    for (const [key, phase, light] of [["sun", "day", { sun: 0.5 }], ["moon.0", "night", { nightFrac: 0.5 }]]) {
      const body = sprites(render(H, { phase, light }), key)[0];
      assert.equal(body.y, Math.round(8 - SPRITES[key].h / 2) + Math.min(0, oy));
      assert.equal(body.x, Math.round(W / 2 - SPRITES[key].w / 2));
      assert.deepEqual([body.w, body.h], [SPRITES[key].w, SPRITES[key].h]);
    }
    const moonrise = sprites(render(H, { light: { nightFrac: 0 } }), "moon.0")[0];
    assert.equal(moonrise.y, 39 + oy);
  }
  for (const weather of [{ cloud: 0.75 }, { fog: 0.5 }, { rain: 0.01 }]) {
    assert.equal(sprites(render(250, { phase: "day", light: { sun: 0.5 }, weather }), "sun").length, 0);
  }
});

test("deep cropping omits empty sky/weather regions rather than emitting negative wrappers", () => {
  for (const H of [75, 30]) {
    const rows = render(H, { weather: { rain: 1, cloud: 0.6, fog: 0.4, smoke: 1, haze: 1, low: 1, thunder: true } });
    assert.equal(sprites(rows, "stars").length, 0);
    assert.equal(sprites(rows, "lowcloud-cap").length, 0);
    assert.ok(rows.every((r) => r.h >= 0 && r.w >= 0));
    if (H === 30) {
      assert.equal(sprites(rows, "rain.a").length + sprites(rows, "splash.a").length, 0);
      assert.equal(rows.filter((r) => ["#8a93a5", "#b5651d", "#d9c9a8", "#dfe6ee", "#1a1f33", "#ffffff"].includes(r.node.props.bg)).length, 0);
    }
  }
});

test("more sky adds tiles, not native animation loops or unstable loop identities", () => {
  const signature = (H) => loops(render(H, { weather: { cloud: 0.6, rain: 0.5, low: 0.8, fog: 0.4, thunder: true }, party: true, season: "winter" }))
    .map(({ row, ...loop }) => ({ id: row.node.props.id, ...loop }));
  assert.deepEqual(signature(250), signature(125));
  const drizzle = sprites(render(250, { weather: { kind: "drizzle", rain: 0.2 } }), "rain.a")[0];
  assert.equal(drizzle.opacity, 0.35 + 0.4 * 0.2);
});
