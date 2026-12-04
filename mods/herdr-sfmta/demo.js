// Demo mode (layout prop `demo: true`): six scripted agents and a scripted sky on a 120 s loop that
// plays every state, weather and the fireworks. `demo: "still"` is the all-idle scene. Pure.
import { CLEAR } from "./sky.js";

export const CYCLE = 120_000;

// [second, status] steps; `present` is [[from, to)] seconds (default: always).
const CAST = [
  { address: "t1", tab: "rhea",   name: "RHEA",   script: [[0, "working"], [40, "blocked"], [55, "working"], [90, "done"], [105, "idle"]] },
  { address: "t2", tab: "rhea",   name: "MESH",   script: [[0, "idle"], [20, "working"], [70, "done"], [80, "idle"]] },
  { address: "t3", tab: "athena", name: "ATHENA", script: [[0, "blocked"], [15, "working"], [60, "done"], [75, "working"]] },
  { address: "t4", tab: "athena", name: "QA",     script: [[0, "working"], [65, "done"], [85, "idle"], [100, "working"]] },
  { address: "t5", tab: "side",   name: "OMP",    script: [[0, "done"], [10, "idle"], [30, "working"], [110, "blocked"]] },
  { address: "t6", tab: "side",   name: "FOG",    present: [[0, 112]], script: [[0, "working"], [50, "idle"], [95, "working"]] },
];
const SKIES = [[0, "day", {}], [20, "day", { fog: 0.8, cloud: 0.75, low: 0.6 }], [40, "golden", { cloud: 0.25 }],
               [60, "dusk", { rain: 0.65, cloud: 1 }], [80, "night", {}], [100, "night", { rain: 1, thunder: 1, cloud: 1 }]];

const present = (c, s) => !c.present || c.present.some(([a, b]) => s >= a && s < b);
const entryAt = (list, s) => list.reduce((cur, e) => (e[0] <= s ? e : cur), list[0]);

export function demoSnapshot(ms, t0 = 0, still = false) {
  const base = t0 + Math.floor(ms / CYCLE) * CYCLE;
  const s = (ms % CYCLE) / 1000;
  const agent = (c, status, since) => ({
    address: c.address, status, since, tab: c.tab, tabName: c.tab, name: c.name, pane: null,
    title: `${c.name}: demo task`, branch: "demo", focused: c.address === "t1",
  });
  if (still) return { agents: CAST.map((c) => agent(c, "idle", null)), phase: "day", weather: CLEAR };
  const sky = entryAt(SKIES, s);
  return {
    agents: CAST.filter((c) => present(c, s)).map((c) => {
      const [at, status] = entryAt(c.script, s);
      return agent(c, status, base + at * 1000);
    }),
    phase: sky[1],
    weather: { ...CLEAR, ...sky[2] },
  };
}

// Ms (on the same clock as `ms`) of the next scripted change after `ms`.
export function demoNextChange(ms) {
  const base = ms - (ms % CYCLE);
  const s = (ms % CYCLE) / 1000;
  const times = [...CAST.flatMap((c) => [...c.script.map(([t]) => t), ...(c.present ?? []).flat()]), ...SKIES.map(([t]) => t), CYCLE / 1000];
  return base + Math.min(...times.filter((t) => t > s)) * 1000;
}
