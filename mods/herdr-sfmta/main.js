// herdr-sfmta: a San Francisco railway where every coding agent is a train. Trains run left to right and
// where one stops is its state: yard = idle, crossing the strip = working, red signal = blocked, Ferry Building = done.
// Layout block props: { demo: true } plays the scripted demo, { demo: "still" } the all-idle scene.
// world.js decides where trains are; draw.js draws them; this file feeds them Herdr's live data.
import { View, div } from "gpui-kit";
import { agents, panes, spaces, settings, props, run, setAgentOrder, readTextFile, appHome, playSound, checking, window as hostWindow } from "herdr";
import { createWorld, step, trainName } from "./world.js";
import { scene } from "./draw.js";
import { lightAt, normalizeReading, fresh, CLEAR } from "./sky.js";
import { season } from "./calendar.js";
import { nightOf } from "./crown.js";
import { demoSnapshot, demoNextChange } from "./demo.js";
import { SCENE } from "./art.gen.js";

const WEATHER = "herdr-sfmta.weather";
const NWS = "https://api.weather.gov/stations/KSFO/observations?limit=12";

export default class SFMTA extends View {
  init(_p, cx) {
    this.demo = props()?.demo ?? false;
    this.size = null; // unknown until the first layout; stepping at a guessed size snaps every train
    this.zoom = 1;
    this.config = { deviceScale: 1.5, sounds: true, weather: true };
    this.hover = null;
    this.wakeAt = null;
    this.world = createWorld(this.demo ? { gap: [2000, 5000] } : {}); // short waits so the two-minute demo shows every state
    this.drawn = new Set(); // train ids already on screen: a train's first frame sits at its segment start
    this.t0 = Date.now();
    try { this.weather = JSON.parse(localStorage.getItem(WEATHER) ?? "null"); } catch { this.weather = null; }
    cx.spawn(async (cx) => {
      const text = await readTextFile(`${appHome()}/mods/herdr-sfmta/config.json`);
      if (text) {
        try { this.config = { ...this.config, ...JSON.parse(text) }; } catch (e) { console.log(`herdr-sfmta: config.json is not valid JSON: ${e}`); }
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

  refreshWeather(cx) {
    if (checking() || this.demo || !this.config.weather || hostWindow()?.visible === false) return;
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

  // Every terminal pane of the shown space's first three tabs that runs an agent is a train; when the agent exits
  // (omp /exit leaves a shell) the train drives off the right edge. Tab 1 is the elevated line, 2 the street,
  // 3 the subway; later tabs (btop) get none. A pane keeps its half (seat) whether or not its neighbour has a train.
  snapshot() {
    const space = spaces().find((s) => s.active) ?? spaces()[0];
    const tabs = new Map((space?.tabs ?? []).filter((t) => t.index <= 3).map((t) => [t.id, t]));
    const agentOf = new Map(agents().map((a) => [a.pane, a]));
    const seats = new Map(), trains = [];
    for (const p of panes()) {
      const tab = tabs.get(p.tab);
      if (!tab || !p.terminal) continue; // mod panes take no seat
      const seat = seats.get(p.tab) ?? 0;
      seats.set(p.tab, seat + 1);
      const a = agentOf.get(p.pane);
      if (!a?.status) continue;
      trains.push({
        address: p.terminal, agent: a.address, status: a.status, since: a.since ?? null,
        tab: p.tab, line: tab.index - 1, seat, tabName: tab.name, name: trainName(a.title, tab.name),
        pane: p.pane, title: a.title, branch: p.branch ?? null, focused: p.focused,
      });
    }
    return { agents: trains };
  }

  render(cx) {
    const now = Date.now();
    const root = div().id("sfmta").size_full().relative().overflow_hidden()
      .on_size_change((size, cx) => {
        const z = Number(settings().zoom) || 1;
        this.size = { width: size.width / z, height: size.height / z };
        this.zoom = z;
        cx.notify();
      });
    if (!this.size) return root;
    const P = 3 / ((Number(this.config.deviceScale) || 1.5) * this.zoom);
    const W = Math.floor(this.size.width / P), H = Math.floor(this.size.height / P);
    const snap = this.demo ? demoSnapshot(now - this.t0, this.t0, this.demo === "still") : this.snapshot();
    const v = (this.view = step(this.world, { width: W, agents: snap.agents }, now));
    // A train's first frame sits at its segment start, so the next frame's `left` change is animated.
    const entering = new Set(v.trains.filter((t) => !this.drawn.has(t.id) && t.seg.from !== t.seg.to && now < t.seg.t0 + t.seg.dur).map((t) => t.id));
    this.drawn = new Set(v.trains.map((t) => t.id));
    if (entering.size) cx.timer.after(16, (cx) => cx.notify());
    if (!this.demo) setAgentOrder(snap.agents.flatMap((a) => (a.agent ? [a.agent] : [])));
    if (v.events.includes("bell") && this.config.sounds && !this.demo) playSound("mods/herdr-sfmta/bell.mp3");
    const d = new Date(now);
    const light = lightAt(d);
    const phase = this.demo ? snap.phase : light.phase;
    const weather = this.demo ? snap.weather : (this.config.weather && fresh(this.weather, now)) || CLEAR;
    // Wake up when the scene next changes on its own (a leg ends, an off-screen wait ends, the party stops).
    const wake = Math.min(v.nextWake ?? Infinity, this.demo === true ? this.t0 + demoNextChange(now - this.t0) : Infinity);
    if (Number.isFinite(wake) && wake !== this.wakeAt) {
      this.wakeTask?.cancel();
      this.wakeAt = wake;
      this.wakeTask = cx.timer.after(Math.max(16, wake - now + 5), (cx) => { this.wakeAt = null; cx.notify(); });
    }
    return root.bg(SCENE.sky.bands[phase][0]).children(scene(v, {
      P, W, H, now, phase, light, weather, season: season(d), night: nightOf(d), clock: { h: d.getHours(), m: d.getMinutes() }, hover: this.hover, ui: this.ui, entering,
    }));
  }
}
