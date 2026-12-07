// Demo mode: scripted agents and sky on a 120 s loop; "still" and "busy" are clear-day scenes. Pure.
import { CLEAR } from "./sky.js";

export const CYCLE = 120_000;

// [second, status] steps; `present` is [[from, to)] seconds (default: always).
const CAST = [
  { address: "t1", name: "MISSION", script: [[0, "working"], [40, "blocked"], [55, "working"], [90, "done"], [105, "idle"]], helpers: [[0, 0], [25, 2], [85, 0]] },
  { address: "t2", name: "CASTRO", script: [[0, "idle"], [20, "working"], [70, "done"], [80, "idle"]] },
  { address: "t3", name: "SUNSET", livery: "powell", script: [[0, "blocked"], [15, "working"], [60, "done"], [75, "working"]], helpers: [[0, 0], [30, 1]] },
  { address: "t4", name: "HAIGHT", livery: "boat", script: [[0, "working"], [65, "done"], [85, "idle"], [100, "working"]], helpers: [[0, 2]] },
  { address: "t5", name: "MARINA", script: [[0, "done"], [10, "idle"], [30, "working"], [110, "blocked"]] },
  { address: "t6", name: "PRESIDIO", present: [[0, 112]], script: [[0, "working"], [50, "idle"], [95, "working"]] },
  { address: "t7", name: "RICHMOND", present: [[35, 120]], script: [[35, "working"], [80, "blocked"], [100, "working"]] },
  { address: "t8", name: "DOGPATCH", present: [[45, 120]], script: [[45, "working"], [75, "done"], [95, "idle"]] },
];
const BUSY = [...CAST, ...["NOPA", "BAYVIEW", "EXCELSIOR", "GLENPARK"].map((name, i) => ({ address: `t${i + 9}`, name }))];
const BUSY_STATUSES = ["working", "working", "blocked", "working", "done", "working", "idle", "working", "idle", "working", "done", "idle"];
const BUSY_HELPERS = [2, 0, 1, 0, 0, 3, 0, 0, 0, 0, 0, 0];
const SKIES = [[0, "day", {}], [20, "day", { fog: 0.8, cloud: 0.75, low: 0.6 }], [40, "golden", { cloud: 0.25 }],
               [60, "dusk", { rain: 0.65, cloud: 1 }], [80, "night", {}], [100, "night", { rain: 1, thunder: 1, cloud: 1 }]];

const present = (c, s) => !c.present || c.present.some(([a, b]) => s >= a && s < b);
const entryAt = (list, s) => list.reduce((cur, e) => (e[0] <= s ? e : cur), list[0]);

export function demoSnapshot(ms, t0 = 0, mode = true) {
  const base = t0 + Math.floor(ms / CYCLE) * CYCLE;
  const s = (ms % CYCLE) / 1000;
  const agent = (c, status, since, helpers = 0) => ({
    address: c.address, seed: c.address, livery: c.livery ?? null, agent: null, status, since, name: c.name, pane: null,
    title: `${c.name}: demo task`, branch: "demo", focused: c.address === "t1", helpers,
    seat: 0, tabIndex: 1, tabName: "", spaceIndex: 0, spaceName: "", program: "", programName: "",
  });
  if (mode === "still") return { agents: CAST.slice(0, 6).map((c) => agent(c, "idle", null)), phase: "day", weather: CLEAR };
  if (mode === "busy") return {
    agents: BUSY.map((c, i) => agent(c, BUSY_STATUSES[i], ["blocked", "done"].includes(BUSY_STATUSES[i]) ? t0 : null, BUSY_HELPERS[i])),
    phase: "day", weather: CLEAR,
  };
  const sky = entryAt(SKIES, s);
  return {
    agents: CAST.filter((c) => present(c, s)).map((c) => {
      const [at, status] = entryAt(c.script, s);
      return agent(c, status, base + at * 1000, c.helpers ? entryAt(c.helpers, s)[1] : 0);
    }),
    phase: sky[1],
    weather: { ...CLEAR, ...sky[2] },
  };
}

// Ms (on the same clock as `ms`) of the next scripted change after `ms`.
export function demoNextChange(ms) {
  const base = ms - (ms % CYCLE);
  const s = (ms % CYCLE) / 1000;
  const times = [...CAST.flatMap((c) => [...c.script.map(([t]) => t), ...(c.helpers ?? []).map(([t]) => t), ...(c.present ?? []).flat()]), ...SKIES.map(([t]) => t), CYCLE / 1000];
  return base + Math.min(...times.filter((t) => t > s)) * 1000;
}
