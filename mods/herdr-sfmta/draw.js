// Turns step()'s view into GPUI elements. Every piece of art is one SVG image (tools/build.py);
// motion is native only: `left` transitions for trains, opacity loops for blinks and pulses.
import { div, image } from "gpui-kit";
import { theme } from "herdr";
import { SPRITES, SCENE } from "./art.gen.js";
import { wait } from "./world.js";

const file = (key, flip, phase) => {
  const s = SPRITES[key];
  return `mods/herdr-sfmta/art/${key}${flip && s.flip ? ".flip" : ""}${s.phased ? "." + phase : ""}.svg`;
};
// Two stacked layers shown alternately, each fully on or off (opacity clamps to 0..1).
const blink = (el, ms, second) =>
  el.loop("opacity", second ? { from: 41, to: -40, period: ms * 2, easing: "linear" } : { from: -40, to: 41, period: ms * 2, easing: "linear" });
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const cut = (s, n) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);
const TONE = { ok: "#ffb000", bad: "#ff4b3e", good: "#4be07a", off: "#6b7280" };

export function scene(v, c) {
  const { P, W, H, phase, weather: wx } = c;
  const oy = H - SCENE.h;
  const mid = Math.floor(W / 2);
  const { sky, center } = SCENE;
  const box = (x, y, w, h) => div().absolute().left(x * P).top((y + oy) * P).w(w * P).h(h * P);
  const img = (key, x, y, flip, dy = oy) => image(file(key, flip, phase)).absolute().left(x * P).top((y + dy) * P).w(SPRITES[key].w * P).h(SPRITES[key].h * P);
  const veil = (color, alpha, bottom) => (alpha > 0 ? [box(0, 0, W, bottom).bg(color).opacity(alpha)] : []);
  // `dy` 0 places the tiles inside a container that already sits at the scene's top
  const tile = (key, y, bottom, dy = oy) => {
    const { w, h } = SPRITES[key];
    const out = [];
    for (let ty = y; ty < (bottom ?? y + 1); ty += h) for (let x = 0; x < W; x += w) out.push(img(key, x, ty, false, dy));
    return out;
  };
  const shown = (it) => {
    if (W < (it.minW ?? 0)) return false;
    const s = it.show;
    if (!s) return true;
    if (s === "party") return v.party;
    if (s.startsWith("season:")) return s.slice(7) === c.season;
    if (s.startsWith("cloud:")) return Math.round(wx.cloud * 6) >= Number(s.slice(6));
    return false;
  };
  const items = (stage) => SCENE.items.filter((it) => it.stage === stage && shown(it)).flatMap((it) => {
    const key = (it.frames ?? [it.sprite])[0];
    if (it.anchor === "tile") return tile(key, it.y);
    const x = it.x ?? 0;
    const left = { left: x, right: W - x - SPRITES[key].w, center: mid + x }[it.anchor];
    return it.frames
      ? it.frames.map((k, i) => blink(img(k, left, it.y, it.flip), it.frameMs ?? 400, i === 1))
      : [img(key, left, it.y, it.flip)];
  });

  const els = [];
  const push = (x) => (Array.isArray(x) ? els.push(...x) : els.push(x));

  // 1. Sky bands.
  const bands = sky.bands[phase];
  bands.forEach((col, i) => {
    const y0 = Math.floor((sky.horizon * i) / bands.length), y1 = Math.floor((sky.horizon * (i + 1)) / bands.length);
    push(box(0, y0, W, y1 - y0).bg(col));
  });
  // 2. Stars, sun, moon.
  if (["night", "dusk", "dawn"].includes(phase) && wx.cloud < 1) push(div().absolute().size_full().opacity(1 - wx.cloud).children(tile("stars", 0)));
  if (!(wx.cloud >= 0.75 || wx.fog >= 0.5 || wx.rain > 0)) {
    const day = c.light.sun > 0 && c.light.sun < 1;
    const key = day ? "sun" : `moon.${c.light.moon}`;
    const t = day ? c.light.sun : c.light.nightFrac;
    const { w, h } = SPRITES[key];
    push(img(key, Math.round(W * (0.08 + 0.84 * t) - w / 2), Math.round(sky.horizon - 6 - Math.sin(Math.PI * t) * sky.sunArc - h / 2)));
  }
  // 3. Far scenery.
  push(items("far"));
  // 4. Sky weather.
  push(veil("#8a93a5", Math.max(0, wx.cloud - 0.5) * 0.6, sky.horizon));
  if (wx.low > 0) push(div().absolute().size_full().opacity(wx.low).children(tile("lowcloud", sky.lowY)));
  if (wx.fog > 0) {
    let bank = div().absolute().left(0).top(0).w((W + 32) * P).h(H * P).opacity(Math.min(1, wx.fog * 1.1)).children(tile("fog", sky.fogY));
    if (wx.fog >= 0.2) bank = bank.loop("left", { from: 0, to: -32 * P, period: 40000, easing: "ease-in-out" });
    push(bank);
  }
  push(veil("#b5651d", wx.smoke * 0.3, sky.rainBottom));
  push(veil("#d9c9a8", wx.haze * 0.25, sky.rainBottom));
  // 5. Scenery behind the trains.
  push(items("back"));
  // 6. Signals.
  for (const s of v.signals) {
    const sh = SPRITES["signal.red"].h, y = SCENE.lines[s.line].railY - sh;
    push(img(s.red ? "signal.red" : "signal.green", s.x - 2, y));
    if (s.red) push(blink(img("signal.glow", s.x - 2, y), 500, false));
  }
  // 7. Trains. The hovered one goes last (it keeps its element state: ids, not order, key it) so its card is on top.
  const hovered = v.trains.find((z) => z.id === c.hover);
  for (const t of v.trains) if (t !== hovered) push(train(t, c, oy));
  // 8. Scenery in front of the trains.
  push(items("fore"));
  // 9. Clock and Coconut.
  const hi = Math.round((c.clock.h % 12) + c.clock.m / 60) % 12;
  push(img(`clock-h.${hi}`, mid + center.clock.x, center.clock.y));
  push(img(`clock-m.${Math.floor(c.clock.m / 5)}`, mid + center.clock.x, center.clock.y));
  const ck = `coconut.${v.coconut}`;
  push(box(mid + center.coconut.x, center.coconut.y, SPRITES[ck].w, SPRITES[ck].h).id("coconut").cursor_pointer()
    .on_click(() => c.ui.onCoconut()).child(image(file(ck, false, phase)).size_full()));
  // 10. Weather in front (the subway stays dry).
  if (wx.rain > 0) {
    const layer = (key, second) => blink(div().absolute().size_full().children(tile(key, 0, sky.rainBottom, 0)), 140, second);
    push(box(0, 0, W, sky.rainBottom).overflow_hidden().opacity(Math.min(0.95, (wx.kind === "drizzle" ? 0.35 : 0.55) + 0.4 * wx.rain))
      .children([layer("rain.a", false), layer("rain.b", true)]));
  }
  if (wx.thunder) {
    push(veil("#1a1f33", 0.25, sky.rainBottom));
    push(box(0, 0, W, sky.rainBottom).bg("#ffffff").loop("opacity", { from: 0, to: 0.45, period: 3800, easing: "ease-in" }));
  }
  if (wx.fog > 0) push(veil("#dfe6ee", wx.fog * 0.22, sky.rainBottom));
  // 11. Station signs.
  v.signs.forEach((name, i) => {
    if (name === null) return;
    const s = center.signs[i];
    push(box(mid + s.x, s.y, 60, 8).flex().justify_center().items_center()
      .child(div().px(4).rounded(3).bg("#1c345a").text_color("#ffffff").text_size(9).whitespace_nowrap().child(name)));
  });
  // 12. Departure boards.
  [v.board.west, v.board.east].forEach((rows, i) => {
    const b = center.boards[i];
    push(box(mid + b.x, b.y, b.w, b.h).id(i ? "board-e" : "board-w").bg("#0d0f14").flex().flex_col().children(rows.map((row, j) => {
      const el = div().h((b.h / 3) * P).w_full().relative();
      if (!row) return el.id(`row:${i}:${j}`);
      const text = (s) => div().absolute().text_size(9).text_color(TONE[row.tone]).whitespace_nowrap().child(s);
      return el.id(`row:${row.address}`).cursor_pointer().on_click(() => c.ui.onClick(row.address))
        .children([text(cut(row.name, 10)).left(3), text(row.text).right(3)]);
    })));
  });
  // 13. The hovered train with its card.
  if (hovered) push(train(hovered, c, oy, true));
  return els;
}

function train(t, c, oy, card = false) {
  const { P, phase } = c;
  const h = SPRITES[`${t.sheet}.lit`].h;
  const rail = SCENE.lines[t.line].railY;
  const kids = [image(file(`${t.sheet}.${t.frame}`, t.flip, phase)).absolute().left(0).top(0).w(t.len * P).h(h * P)];
  if (t.balloon) {
    const b = SPRITES[`balloon.${t.balloon}`];
    kids.push(image(file(`balloon.${t.balloon}`, false, phase)).absolute().left((t.flip ? -(b.w + 2) : t.len + 2) * P).top(-6 * P).w(b.w * P).h(b.h * P)
      .loop("opacity", t.balloon === "alert" ? { from: 0.55, to: 1, period: 900 } : { from: 0.6, to: 1, period: 1600 }));
  }
  const s = t.info.status;
  const [bg, fg] = t.info.focused ? [theme().accent ?? "#f2c14e", "#0a0c14"]
    : s === "blocked" ? ["#b3261e", "#ffffff"] : s === "done" ? ["#1f7a3f", "#ffffff"] : ["#0a0c14cc", "#ffffff"];
  kids.push(div().absolute().left(0).top(-9 * P).w(t.len * P).flex().flex_row().justify_center()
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
    .transition("left", { duration: Math.max(1, t.seg.dur), easing: "ease-in-out" })
    .cursor_pointer()
    .on_hover((hovered, cx) => c.ui.onHover(t.id, hovered, cx))
    .on_click(() => c.ui.onClick(t.address))
    .children(kids);
}
