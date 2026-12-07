// Pure train placement, persistent seats and live helper counts.
export const LEVELS = ["elevated", "street", "subway"];
export const SIDES = ["west", "east"];
export const RULES = ["spread", "tab", "space", "program"];

const text = (s) => typeof s === "string" ? s.trim().toLowerCase() : null;
const tabMatcher = (v) => typeof v === "string" || (Number.isInteger(v) && v > 0);
const matchers = { space: (v) => typeof v === "string", tab: tabMatcher, program: (v) => typeof v === "string", name: (v) => typeof v === "string" };

export function cleanPins(raw, liveries = new Map()) {
  if (!Array.isArray(raw)) return { pins: [], dropped: 0 };
  const pins = [];
  for (const p of raw) {
    if (p === null || typeof p !== "object" || Array.isArray(p)
      || !Object.entries(matchers).some(([k, valid]) => valid(p[k]))) continue;
    if (p.livery !== undefined) {
      const livery = text(p.livery), place = liveries.get(livery);
      if (!place || (p.level !== undefined && p.level !== LEVELS[place.line])
        || (p.side !== undefined && p.side !== SIDES[place.half])) continue;
      pins.push({ ...p, level: LEVELS[place.line], side: SIDES[place.half], livery });
    } else if (LEVELS.includes(p.level) && (p.side === undefined || SIDES.includes(p.side))) pins.push(p);
  }
  return { pins, dropped: raw.length - pins.length };
}

const matches = (p, a) => (p.space === undefined || (typeof p.space === "string" && text(p.space) === text(a.spaceName)))
  && (p.tab === undefined || (typeof p.tab === "number" ? p.tab === a.tabIndex : typeof p.tab === "string" && text(p.tab) === text(a.tabName)))
  && (p.program === undefined || (typeof p.program === "string" && (text(p.program) === text(a.program) || text(p.program) === text(a.programName))))
  && (p.name === undefined || (typeof p.name === "string" && text(p.name) === text(a.name)));

export function assign(agents, opts, memory = {}, alive = null) {
  const present = alive ?? new Set(agents.map((a) => a.address));
  const next = new Map(Object.entries(memory).filter(([address]) => present.has(address)));
  const pins = agents.map((a) => opts.pins.find((p) => matches(p, a)));
  const programs = opts.levels === "program" ? [...new Set(agents.filter((_, i) => !pins[i])
    .map((a) => a.program.toLowerCase()))].sort((a, b) => a.localeCompare(b)) : [];
  const used = [new Set(), new Set(), new Set()];
  const placed = new Array(agents.length), pending = [];
  const put = (i, address, tag, line, seat) => {
    used[line].add(seat);
    next.set(address, { tag, line, seat });
    placed[i] = { address, line, half: seat % 2, rank: Math.floor(seat / 2), pinned: tag === "pin",
      livery: pins[i]?.livery ?? null };
  };

  // Reserve remembered seats before newcomers take the lowest free spots.
  agents.forEach((a, i) => {
    const pin = pins[i];
    if (pin?.side !== undefined || (!pin && opts.levels === "tab")) {
      placed[i] = { address: a.address,
        line: pin ? LEVELS.indexOf(pin.level) : (a.tabIndex - 1) % 3,
        half: pin ? SIDES.indexOf(pin.side) : a.seat % 2, rank: 1000 + i, pinned: Boolean(pin), livery: pin?.livery ?? null };
      next.delete(a.address);
      return;
    }
    let tag = "spread", line;
    if (pin) { tag = "pin"; line = LEVELS.indexOf(pin.level); }
    else if (opts.levels === "space") { tag = "space"; line = a.spaceIndex % 3; }
    else if (opts.levels === "program") { tag = "program"; line = programs.indexOf(a.program.toLowerCase()) % 3; }
    const old = next.get(a.address);
    if (old && old.tag === tag && (line === undefined || old.line === line) && !used[old.line].has(old.seat)) {
      put(i, a.address, tag, old.line, old.seat);
    } else pending.push({ i, address: a.address, tag, line });
  });

  let spot = 0;
  const seats = [0, 0, 0];
  for (const a of pending) {
    let line = a.line, seat;
    if (a.tag === "spread") {
      do {
        line = Math.floor((spot % 6) / 2);
        seat = 2 * Math.floor(spot / 6) + (spot % 2);
        spot++;
      } while (used[line].has(seat));
    } else {
      while (used[line].has(seats[line])) seats[line]++;
      seat = seats[line]++;
    }
    put(a.i, a.address, a.tag, line, seat);
  }
  return { placed, memory: Object.fromEntries(next) };
}

const prefixOf = (ad) => (ad.includes("/") ? ad.slice(0, ad.indexOf("/") + 1) : "");
const parentOf = (t) => (t.parent ? (t.parent.includes("/") ? t.parent : prefixOf(t.address) + t.parent) : null);

export function countHelpers(trains, terminals) {
  const byAddr = new Map(terminals.map((t) => [t.address, t]));
  const counts = new Map([...trains].map((address) => [address, 0]));
  for (const t of terminals) {
    if (t.state !== "live" || trains.has(t.address)) continue;
    let current = t;
    for (let hop = 0; hop < 16; hop++) {
      const parent = parentOf(current);
      if (parent === null) break;
      if (trains.has(parent)) {
        counts.set(parent, counts.get(parent) + 1);
        break;
      }
      current = byAddr.get(parent);
      if (!current) break;
    }
  }
  return counts;
}
