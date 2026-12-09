// Turns step()'s view into GPUI elements. Every piece of art is one SVG image (tools/build.py);
// motion is native only: linear `left` transitions for trains, opacity loops for blinks, pulses and lights.
import { div, image } from "gpui-kit";
import { theme } from "herdr";
import { SPRITES, SCENE } from "./art.gen.js";
import { wait } from "./world.js";
import { crown, BEAT_MS } from "./crown.js";

const file = (key, flip, phase) => {
  const s = SPRITES[key];
  return `mods/herdr-sfmta/art/${key}${flip && s.flip ? ".flip" : ""}${s.phased ? "." + phase : ""}.svg`;
};
// Two stacked layers shown alternately (opacity clamps to 0..1). The swings add up to more than 2, so at the
// swap both layers are opaque for a moment: with less, both are part see-through and the scene shows through.
const blink = (el, ms, second) =>
  el.loop("opacity", second ? { from: 42, to: -39, period: ms * 2, easing: "linear" } : { from: -39, to: 42, period: ms * 2, easing: "linear" });
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const cut = (s, n) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);
const TONE = { ok: "#ffb000", bad: "#ff4b3e", good: "#4be07a", off: "#6b7280" };
const BOB_MS = 200; // one rolling frame; the two frames bob the car bodies
const DIP_MS = 500; // how long a flickering lamp stays dim
const FLIP_MS = 3000; // two-row boards flip every 3 s; larger boards show middle rows for 3 s, end rows for 6 s
// Shows `el` (a lamp's dim overlay) for DIP_MS once every `period`: it is opaque only at the top of the swing.
// Hidden to start with, so a new overlay doesn't flash before its loop takes over.
const dip = (el, period) => el.opacity(0).loop("opacity", { from: 8 * (1 - period / DIP_MS), to: 8, period, easing: "linear" });

export function scene(v, c) {
  const { P, W, H, phase, weather: wx } = c;
  const oy = H - SCENE.h, extra = Math.max(0, oy);
  const mid = Math.floor(W / 2);
  const { sky, center } = SCENE;
  const lit = ["dusk", "night", "dawn"].includes(phase); // windows, lamps and bridge lights are on
  const box = (x, y, w, h, dy = oy) => div().absolute().left(x * P).top((y + dy) * P).w(w * P).h(h * P);
  const img = (key, x, y, flip, dy = oy) => image(file(key, flip, phase)).absolute().left(x * P).top((y + dy) * P).w(SPRITES[key].w * P).h(SPRITES[key].h * P);
  const veil = (color, alpha, bottom) => (alpha > 0 && bottom > 0 ? [box(0, 0, W, bottom, 0).bg(color).opacity(alpha)] : []);
  // `dy` 0 places the tiles inside a container that already sits at the scene's top
  const tile = (key, y, bottom, dy = oy, width = W) => {
    const { w, h } = SPRITES[key];
    const out = [];
    for (let ty = y; ty < (bottom ?? y + 1); ty += h) for (let x = 0; x < width; x += w) out.push(img(key, x, ty, false, dy));
    return out;
  };
  const shown = (it) => {
    if (W < (it.minW ?? 0)) return false;
    const s = it.show;
    if (!s) return true;
    if (s === "party") return v.party;
    if (s === "lit") return lit;
    if (s === "rain") return wx.rain > 0;
    if (s.startsWith("season:")) return s.slice(7) === c.season;
    if (s.startsWith("cloud:")) return Math.round(wx.cloud * 6) >= Number(s.slice(6));
    return false;
  };
  // `line` keeps only the items of one line (the platform edges carry it).
  const items = (stage, line) => SCENE.items.flatMap((it, n) => {
    if (it.stage !== stage || !shown(it) || (line !== undefined && it.line !== line)) return [];
    const keys = it.frames ?? [it.sprite];
    const x = it.x ?? 0;
    const left = { left: x, right: W - x - SPRITES[keys[0]].w, center: mid + x }[it.anchor];
    const tiled = it.anchor === "tile";
    let y = it.y;
    if (it.show?.startsWith("cloud:")) y -= Math.round(extra * (1 - y / (sky.horizon - SPRITES[keys[0]].h)));
    else if (it.show === "party" || it.show === "season:fleetweek") y -= Math.round(extra / 2);
    // One element per animated frame (a tiled frame animates with a single loop). Its id keeps the loop
    // running when other elements come and go, or the phase changes the picture.
    const one = (k, i = 0) => (tiled ? div().absolute().size_full().children(tile(k, y)) : div().absolute().size_full().child(img(k, left, y, it.flip))).id(`it:${n}:${i}`);
    if (it.frames && !(it.animate === "lit" && !lit)) {
      const ms = it.frameMs ?? 400;
      // one number: the two frames take turns. Two numbers: each frame comes and goes at its own pace.
      return keys.map((k, i) => (Array.isArray(ms) ? blink(one(k, i), ms[i], false) : blink(one(k, i), ms, i === 1)));
    }
    if (tiled) return tile(keys[0], y);
    if (it.pulse) return [one(keys[0]).loop("opacity", { from: 0.15, to: 1, period: it.pulse })];
    if (it.dip) return [dip(one(keys[0]), it.dip)];
    return [img(keys[0], left, y, it.flip)];
  });

  const els = [];
  const push = (x) => (Array.isArray(x) ? els.push(...x) : els.push(x));

  // 1. Sky bands.
  const bands = sky.bands[phase];
  bands.forEach((col, i) => {
    const y0 = i === 0 ? -extra : Math.floor((sky.horizon * i) / bands.length), y1 = Math.floor((sky.horizon * (i + 1)) / bands.length);
    push(box(0, y0, W, y1 - y0).bg(col));
  });
  // 2. Stars (a third of them twinkle, in two groups), sun, moon.
  const starBottom = Math.max(0, sky.horizon + oy);
  if (lit && wx.cloud < 1 && starBottom > 0) {
    const keys = ["stars", "stars-tw.a", "stars-tw.b"], layers = keys.map(() => []);
    const { w, h } = SPRITES.stars;
    for (let y = 0, row = 0; y < starBottom; y += h, row++) {
      for (let x = -((row * 73) % w); x < W; x += w) {
        keys.forEach((key, i) => layers[i].push(img(key, x, y, false, 0)));
      }
    }
    const twinkle = (k, tiles, period) => div().id(`stars:${k}`).absolute().size_full().children(tiles).loop("opacity", { from: 0.15, to: 1, period });
    push(box(0, 0, W, starBottom, 0).overflow_hidden().opacity(1 - wx.cloud)
      .children([...layers[0], twinkle("a", layers[1], 2600), twinkle("b", layers[2], 3700)]));
  }
  if (!(wx.cloud >= 0.75 || wx.fog >= 0.5 || wx.rain > 0)) {
    const day = c.light.sun > 0 && c.light.sun < 1;
    const key = day ? "sun" : `moon.${c.light.moon}`;
    const t = day ? c.light.sun : c.light.nightFrac;
    const { w, h } = SPRITES[key];
    push(img(key, Math.round(W * (0.08 + 0.84 * t) - w / 2), Math.round(sky.horizon - 6 - Math.sin(Math.PI * t) * (sky.sunArc + extra) - h / 2)));
  }
  // 3. Far scenery, then the lights on Salesforce Tower's crown.
  push(items("far"));
  if (lit) push(crownLights(c, mid, oy));
  // 4. The fog bank on the bay, behind the hills. All other weather is drawn in front (step 10).
  if (wx.fog > 0) {
    let bank = div().absolute().left(0).top(0).w((W + 32) * P).h(H * P).opacity(Math.min(1, wx.fog * 1.1)).children(tile("fog", sky.fogY, undefined, oy, W + 32));
    if (wx.fog >= 0.2) bank = bank.loop("left", { from: 0, to: -32 * P, period: 40000, easing: "ease-in-out" });
    push(bank);
  }
  // 5. Scenery behind the trains.
  push(items("back"));
  // 6. Signals.
  for (const s of v.signals) {
    const sh = SPRITES["signal.red"].h, y = SCENE.lines[s.line].railY - sh;
    push(img(s.red ? "signal.red" : "signal.green", s.x - 2, y));
    if (s.red) push(blink(img("signal.glow", s.x - 2, y), 500, false));
  }
  // 7. Trains: rolling ones first, so they pass behind standing ones. The hovered one goes last
  //    (it keeps its element state: ids, not order, key it) so its card is on top.
  const hovered = v.trains.find((z) => z.id === c.hover);
  for (const t of [...v.trains].sort((a, b) => (b.frame === "roll") - (a.frame === "roll"))) if (t !== hovered) push(train(t, c, oy));
  // 8. The platform edges at the Ferry Building, in front of the wheels, then the scenery in front of the trains.
  push(items("platform"));
  push(items("fore"));
  // 9. Clock and Coconut.
  const hi = Math.round((c.clock.h % 12) + c.clock.m / 60) % 12;
  push(img(`clock-h.${hi}`, mid + center.clock.x, center.clock.y));
  push(img(`clock-m.${Math.floor(c.clock.m / 5)}`, mid + center.clock.x, center.clock.y));
  const ck = `coconut.${v.coconut}`;
  push(box(mid + center.coconut.x, center.coconut.y, SPRITES[ck].w, SPRITES[ck].h).id("coconut").cursor_pointer()
    .on_click(() => c.ui.onCoconut()).child(image(file(ck, false, phase)).size_full()));
  if (v.coconut === "nap") push(["a", "b"].map((k, i) => blink(img(`zzz.${k}`, mid + center.zzz.x, center.zzz.y), 600, i === 1)));
  // 10. Weather, in front of both street levels, trains and tags included (the subway stays dry).
  const rb = Math.max(0, sky.rainBottom + oy);
  push(veil("#8a93a5", Math.max(0, wx.cloud - 0.5) * 0.6, rb));
  push(veil("#b5651d", wx.smoke * 0.3, rb));
  push(veil("#d9c9a8", wx.haze * 0.25, rb));
  if (wx.low > 0) {
    const cap = Math.max(0, sky.lowY + oy);
    push(div().absolute().size_full().opacity(Math.min(0.5, wx.low)).children([
      ...(cap > 0 ? [box(0, 0, W, cap, 0).overflow_hidden().children(tile("lowcloud-cap", 0, cap, 0))] : []),
      ...tile("lowcloud", sky.lowY),
    ]));
  }
  if (wx.fog > 0) {
    // capped so the name tags under the wisps stay readable
    let wisps = div().absolute().left(0).top(0).w((W + 32) * P).h(H * P).opacity(Math.min(0.45, wx.fog * 0.5))
      .children(tile("fogfront", sky.fogFrontY, undefined, oy, W + 32));
    if (wx.fog >= 0.2) wisps = wisps.loop("left", { from: -32 * P, to: 0, period: 28000, easing: "ease-in-out" });
    push(wisps);
    push(veil("#dfe6ee", wx.fog * 0.15, rb));
  }
  if (wx.rain > 0 && rb > 0) {
    // each blinking layer holds its rain and its splashes on the deck and the street: two loops in all
    const layer = (ab, second) => blink(div().absolute().size_full()
      .children([...tile(`rain.${ab}`, 0, rb, 0), ...sky.splash.flatMap((y) => tile(`splash.${ab}`, y + oy, undefined, 0))]), 140, second);
    push(box(0, 0, W, rb, 0).overflow_hidden().opacity(Math.min(0.95, (wx.kind === "drizzle" ? 0.35 : 0.55) + 0.4 * wx.rain))
      .children([layer("a", false), layer("b", true)]));
  }
  if (wx.thunder && rb > 0) {
    push(veil("#1a1f33", 0.25, rb));
    push(box(0, 0, W, rb, 0).bg("#ffffff").loop("opacity", { from: 0, to: 0.45, period: 3800, easing: "ease-in" }));
  }
  // 11. Station signs.
  v.signs.forEach((name, i) => {
    if (name === null) return;
    const s = center.signs[i];
    push(box(mid + s.x, s.y, 60, 8).flex().justify_center().items_center()
      .child(div().px(4).rounded(3).bg("#1c345a").text_color("#ffffff").text_size(9).whitespace_nowrap().child(name)));
  });
  // 12. Departure boards.
  [v.board.west, v.board.east].forEach((cells, i) => {
    const b = center.boards[i];
    push(box(mid + b.x, b.y, b.w, b.h).id(i ? "board-e" : "board-w").bg("#0d0f14").flex().flex_col().children(cells.map((cell, j) => {
      const el = div().id(`row:${i}:${j}`).h((b.h / 3) * P).w_full();
      if (!cell) return el;
      const row = (el, r) => {
        const text = (s) => div().text_size(9).text_color(TONE[r.tone]).whitespace_nowrap().child(s);
        // centred in the row, so the bottom row's text keeps clear of the frame
        return el.flex().flex_row().items_center().justify_between().px(3)
          .children([text(cut(r.name, 10)), text(r.text)]);
      };
      const target = el.cursor_pointer().on_click(() => c.ui.onClick(cell.focus));
      const K = cell.rows.length, S = 60;
      if (K === 1) return row(target, cell.rows[0]);
      return target.relative().children(cell.rows.map((r, k) => {
        const layer = row(div().id(`flip:${i}:${j}:${k}`).absolute().size_full().bg("#0d0f14"), r);
        return k ? layer.opacity(0).loop("opacity", { from: (-S * k) / K, to: S * (1 - k / K), period: (K === 2 ? K : 2 * K) * FLIP_MS, easing: "linear" }) : layer;
      }));
    })));
  });
  // 13. The hovered train with its card, and its line's platform edge over its wheels again.
  if (hovered) {
    push(train(hovered, c, oy, true));
    push(items("platform", hovered.line));
  }
  return els;
}

// The night's light piece as stacked frames. Frame k is opaque while a shared swing is past k/K, so the top
// visible frame steps 0..K-1 and back again: one beat per frame, with one loop per frame.
function crownLights(c, mid, oy) {
  const { x, y, cell, rows } = SCENE.crown, { P } = c;
  const frames = crown(c.night, rows), K = frames.length, S = 60;
  return frames.map((runs, k) => {
    const layer = div().id(`crown:${k}`).absolute().left((mid + x) * P).top((y + oy) * P).w(Math.max(...rows.map(([first, n]) => first + n)) * cell * P).h(rows.length * P)
      .children(runs.map((r) => div().absolute().left(r.cell * cell * P).top(r.row * P).w(r.cells * cell * P).h(P).bg(r.color)));
    return k ? layer.opacity(0).loop("opacity", { from: (-S * k) / K, to: S * (1 - k / K), period: 2 * K * BEAT_MS, easing: "linear" }) : layer;
  });
}

function train(t, c, oy, card = false) {
  const { P, phase } = c;
  const h = SPRITES[`${t.sheet}.lit`].h;
  const rail = SCENE.lines[t.line].railY;
  const kids = t.parts.flatMap((part) => {
    const ph = SPRITES[`${part.sheet}.lit`].h;
    const body = (frame) => image(file(`${part.sheet}.${frame}`, false, phase))
      .absolute().left(part.x * P).top((h - ph) * P).w(part.w * P).h(ph * P);
    return t.frame === "roll" ? [blink(body("roll-a"), BOB_MS, false), blink(body("roll-b"), BOB_MS, true)] : [body(t.frame)];
  });
  if (t.balloon) { // above the cab at the front, its tail pointing down at the cab
    const b = SPRITES[`balloon.${t.balloon}`];
    kids.push(image(file(`balloon.${t.balloon}`, false, phase)).absolute().left((t.len - 6) * P).top(-(b.h + 1) * P).w(b.w * P).h(b.h * P)
      .loop("opacity", t.balloon === "alert" ? { from: 0.55, to: 1, period: 900 } : { from: 0.6, to: 1, period: 1600 }));
  }
  const s = t.info.status;
  const [bg, fg] = t.info.focused ? [theme().accent ?? "#f2c14e", "#0a0c14"]
    : s === "blocked" ? ["#b3261e", "#ffffff"] : s === "done" ? ["#1f7a3f", "#ffffff"] : ["#0a0c14cc", "#ffffff"];
  kids.push(div().absolute().left(t.parts[0].x * P).top(-9 * P).w(t.parts[0].w * P).flex().flex_row().justify_center()
    .child(div().px(4).rounded(4).bg(bg).text_color(fg).text_size(10).whitespace_nowrap().child(t.label)));
  if (card) {
    // A child of the train, so it travels with it. Clamped against where the train is headed.
    const i = t.info, th = theme(), W = c.W;
    const lines = [`${i.name} · ${i.status}${i.since != null ? " " + wait(c.now - i.since) : ""}`];
    if (i.title) lines.push(cut(i.title, 60));
    if (i.branch) lines.push(`⎇ ${i.branch}`);
    kids.push(div().absolute().left((clamp(t.seg.to, 2, W - 130) - t.seg.to) * P).top((t.line === 0 ? h + 3 : -30) * P)
      .px(6).py(4).rounded(6).bg(th.popover ?? "#1b1e28").text_size(10).text_color(th.foreground ?? "#ffffff").flex().flex_col()
      .children(lines.map((s) => div().whitespace_nowrap().child(s))));
  }
  return div().id(t.id).absolute().left((c.entering?.has(t.id) ? t.seg.from : t.seg.to) * P).top((rail - h + oy) * P).w(t.len * P).h(h * P)
    .transition("left", { duration: Math.max(1, t.seg.dur), easing: "linear" })
    .cursor_pointer()
    .on_hover((hovered, cx) => c.ui.onHover(t.id, hovered, cx))
    .on_click(() => c.ui.onClick(t.address))
    .children(kids);
}
