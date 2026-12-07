// herdr-sfmta: a San Francisco railway where every coding agent is a train. Trains run left to right and
// where one stops is its state: yard = idle, crossing the strip = working, red signal = blocked, Ferry Building = done.
// Layout block props: { demo: true } plays the scripted demo, "still" shows six idle trains, "busy" twelve.
// world.js decides where trains are; draw.js draws them; this file places Herdr's agents using live layout options.
import { View, div } from "gpui-kit";
import { agents, panes, spaces, terminals, settings, layoutOptions, props, run, setAgentOrder, readTextFile, appHome, playSound, checking, window as hostWindow } from "herdr";
import { createWorld, step, trainName } from "./world.js";
import { scene } from "./draw.js";
import { lightAt, normalizeReading, fresh, CLEAR } from "./sky.js";
import { season } from "./calendar.js";
import { nightOf } from "./crown.js";
import { demoSnapshot, demoNextChange } from "./demo.js";
import { sfClock } from "./sftime.js";
import { assign, cleanPins, countHelpers } from "./placement.js";
import { LIVERIES } from "./livery.js";
import { SCENE } from "./art.gen.js";

const WEATHER = "herdr-sfmta.weather";
const PLACES = "herdr-sfmta.places";
const ROLLS = "herdr-sfmta.rolls";
const NWS = "https://api.weather.gov/stations/KSFO/observations?limit=12";

export default class SFMTA extends View {
  init(_p, cx) {
    this.demo = props()?.demo ?? false;
    this.size = null; // unknown until the first layout; stepping at a guessed size snaps every train
    this.zoom = 1;
    this.pins = [];
    this.demoPlaces = {};
    try {
      this.placesText = localStorage.getItem(PLACES) ?? "{}";
      this.places = JSON.parse(this.placesText);
    } catch {
      this.placesText = "{}";
      this.places = {};
    }
    try {
      this.rollsText = localStorage.getItem(ROLLS) ?? "{}";
      this.rolls = JSON.parse(this.rollsText);
      if (!this.rolls || typeof this.rolls !== "object" || Array.isArray(this.rolls)) this.rolls = {};
    } catch {
      this.rollsText = "{}";
      this.rolls = {};
    }
    this.hover = null;
    this.wakeAt = null;
    this.world = createWorld(this.demo ? { gap: [2000, 5000] } : {}); // short waits so the two-minute demo shows every state
    this.drawn = new Set(); // train ids already on screen: a train's first frame sits at its segment start
    this.t0 = Date.now();
    try { this.weather = JSON.parse(localStorage.getItem(WEATHER) ?? "null"); } catch { this.weather = null; }
    cx.spawn(async (cx) => {
      const text = await readTextFile(`${appHome()}/mods/herdr-sfmta/config.json`);
      if (text) {
        try {
          const { pins, dropped } = cleanPins(JSON.parse(text)?.pins, LIVERIES);
          this.pins = pins;
          if (dropped) console.log(`herdr-sfmta: ignored ${dropped} invalid pin(s) in config.json`);
        } catch (e) { console.log(`herdr-sfmta: config.json is not valid JSON: ${e}`); }
      }
      cx.notify();
      this.refreshWeather(cx);
    });
    cx.timer.every(30_000, (cx) => cx.notify()); // clock, wait times, sky phase
    cx.timer.every(600_000, (cx) => this.refreshWeather(cx));
    this.ui = {
      onHover: (id, hovered, cx) => {
        const next = hovered ? id : this.hover === id ? null : this.hover;
        if (next !== this.hover) { this.hover = next; cx.notify(); }
      },
      onClick: (address) => {
        const pane = this.view?.trains.find((t) => t.address === address)?.info.pane;
        if (pane) run("pane.focus", { pane });
      },
      onCoconut: () => { if (this.view?.needs[0]) this.ui.onClick(this.view.needs[0]); },
    };
  }

  opts() {
    const o = layoutOptions();
    return { levels: o.levels ?? "spread", scope: o.scope ?? "all", display_scale: o.display_scale ?? "auto", bell: o.bell ?? true, weather: o.weather ?? true };
  }

  refreshWeather(cx) {
    if (checking() || this.demo || !this.opts().weather || hostWindow()?.visible === false) return;
    cx.spawn(async (cx) => {
      try {
        const r = await fetch(NWS, { headers: { "User-Agent": "herdr-sfmta (github.com/jaredlyon/herdr-sfmta)", Accept: "application/geo+json" } });
        const reading = (await r.json()).features.map(normalizeReading).find(Boolean);
        if (reading) {
          this.weather = reading;
          localStorage.setItem(WEATHER, JSON.stringify(reading));
          cx.notify();
        }
      } catch (e) {
        console.log("herdr-sfmta: weather fetch failed: " + e);
      }
    });
  }

  // Terminal panes with an agent status get trains across all spaces, or only the shown space.
  // Shells keep their By tab seat; persistent places and paint seeds survive while their agent panes live.
  snapshot(o) {
    const allSpaces = spaces(), tabOf = new Map();
    allSpaces.forEach((space, spaceIndex) => {
      for (const tab of space.tabs) tabOf.set(tab.id, { tab, space, spaceIndex });
    });
    const scope = new Set((o.scope === "shown" ? [allSpaces.find((s) => s.active) ?? allSpaces[0]] : allSpaces).filter(Boolean).map((s) => s.id));
    const agentOf = new Map(agents().map((a) => [a.pane, a]));
    const seats = new Map(), list = [], alive = new Set();
    for (const p of panes()) {
      if (!p.terminal) continue; // mod panes take no seat
      const seat = seats.get(p.tab) ?? 0;
      seats.set(p.tab, seat + 1);
      const a = agentOf.get(p.pane);
      if (!a?.status) continue;
      alive.add(p.terminal);
      const entry = tabOf.get(p.tab);
      if (!entry || !scope.has(entry.space.id)) continue;
      const { tab, space, spaceIndex } = entry;
      const program = a.program?.key ?? a.app ?? "", programName = a.program?.name ?? a.app ?? "";
      list.push({
        address: p.terminal, agent: a.address, status: a.status, since: a.since ?? null,
        seat, tabIndex: tab.index, tabName: tab.name, spaceIndex, spaceName: space.name, program, programName,
        name: trainName({ title: a.title, paneName: a.pane_name, tabName: tab.name, tabNamed: tab.named,
          programName, programKey: a.program?.key, app: a.app, address: p.terminal }),
        pane: p.pane, title: a.title, branch: p.branch ?? null, focused: p.focused,
      });
    }
    const records = terminals(), byAddress = new Map(records.map((rec) => [rec.address, rec]));
    const rolls = Object.fromEntries([...alive].map((address) => [
      address, this.rolls[address] ?? `${address}:${byAddress.get(address)?.foreground?.pid ?? Math.floor(Math.random() * 2 ** 32)}`,
    ]));
    const rollsText = JSON.stringify(rolls);
    if (rollsText !== this.rollsText) {
      localStorage.setItem(ROLLS, rollsText);
      this.rollsText = rollsText;
      this.rolls = rolls;
    }
    const helpers = countHelpers(alive, records);
    const { placed, memory } = assign(list, { levels: o.levels, pins: this.pins }, this.places, alive);
    const text = JSON.stringify(memory);
    if (text !== this.placesText) {
      localStorage.setItem(PLACES, text);
      this.placesText = text;
      this.places = memory;
    }
    return { agents: list.map((a, i) => ({ ...a, ...placed[i], seed: this.rolls[a.address], helpers: helpers.get(a.address) ?? 0 })) };
  }

  render(cx) {
    const now = Date.now();
    const o = this.opts();
    const root = div().id("sfmta").size_full().relative().overflow_hidden()
      .on_size_change((size, cx) => {
        const z = Number(settings().zoom) || 1;
        this.size = { width: size.width / z, height: size.height / z };
        this.zoom = z;
        cx.notify();
      });
    if (!this.size) return root;
    const ds = o.display_scale === "auto" ? (hostWindow()?.platform === "macos" ? 2 : 1) : Number(o.display_scale) / 100;
    const k = Math.max(1, Math.floor((this.size.height * this.zoom * ds) / SCENE.h + 0.02));
    const P = k / (ds * this.zoom);
    const W = Math.floor(this.size.width / P), H = Math.floor(this.size.height / P);
    const snap = this.demo ? demoSnapshot(now - this.t0, this.t0, this.demo) : this.snapshot(o);
    let agents = snap.agents;
    if (this.demo) {
      const { placed, memory } = assign(agents, { levels: "spread", pins: [] }, this.demoPlaces);
      this.demoPlaces = memory;
      agents = agents.map((a, i) => ({ ...a, ...placed[i], livery: a.livery }));
    }
    const v = (this.view = step(this.world, { width: W, levels: this.demo ? "spread" : o.levels, agents }, now));
    // A train's first frame sits at its segment start, so the next frame's `left` change is animated.
    const entering = new Set(v.trains.filter((t) => !this.drawn.has(t.id) && t.seg.from !== t.seg.to && now < t.seg.t0 + t.seg.dur).map((t) => t.id));
    this.drawn = new Set(v.trains.map((t) => t.id));
    if (entering.size) cx.timer.after(16, (cx) => cx.notify());
    if (!this.demo) setAgentOrder(snap.agents.flatMap((a) => (a.agent ? [a.agent] : [])));
    if (v.events.includes("bell") && o.bell && !this.demo) playSound("mods/herdr-sfmta/bell.mp3");
    const c = sfClock(now);
    const light = lightAt(c);
    const phase = this.demo ? snap.phase : light.phase;
    const weather = this.demo ? snap.weather : (o.weather && fresh(this.weather, now)) || CLEAR;
    // Wake up when the scene next changes on its own (a leg ends, an off-screen wait ends, the party stops).
    const wake = Math.min(v.nextWake ?? Infinity, this.demo === true ? this.t0 + demoNextChange(now - this.t0) : Infinity);
    if (Number.isFinite(wake) && wake !== this.wakeAt) {
      this.wakeTask?.cancel();
      this.wakeAt = wake;
      this.wakeTask = cx.timer.after(Math.max(16, wake - now + 5), (cx) => { this.wakeAt = null; cx.notify(); });
    }
    return root.bg(SCENE.sky.bands[phase][0]).children(scene(v, {
      P, W, H, now, phase, light, weather, season: season(c), night: nightOf(c), clock: { h: c.hours, m: c.minutes }, hover: this.hover, ui: this.ui, entering,
    }));
  }
}
