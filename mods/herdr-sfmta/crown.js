// Salesforce Tower's crown: a different light piece every night, in holiday colours on holiday nights.
// The pieces, the nightly choice, the palettes and the dates are the Athena shipping lane's (qa-site line-port.js). Pure.

export const BEAT_MS = 640;
const rnd = (a, b = 0) => {
  let n = Math.imul(((a | 0) * 374761393 + (b | 0) * 668265263) | 0, 1274126177);
  n ^= n >>> 15; n = Math.imul(n, 2246822519); n ^= n >>> 13;
  return ((n >>> 0) % 4096) / 4096;
};
// `piece` pins a light pattern; otherwise the night's random one runs in these colours.
const FEST = {
  lunar: { colors: ["#d63a2f", "#e8b23a"] }, valentine: { colors: ["#e0457b", "#f28cb1", "#c8243c"] },
  holi: { colors: ["#e23b3b", "#f2c12e", "#2f6fde", "#2fae5a", "#d14fb8"] },
  pride: { colors: ["#e24040", "#f08a2c", "#f2d33a", "#3fae54", "#3b6fd8", "#8a4fc8"], piece: 0 },
  july4: { colors: ["#d23a3a", "#f2f0ea", "#2f5bd0"] }, halloween: { colors: ["#f0802c", "#7a3fb8"] },
  muertos: { colors: ["#f2a02c", "#d43f8d", "#2fb5b0", "#8a4fc8"] }, diwali: { colors: ["#f6c445", "#f08a2c", "#ffe7a3", "#d9572b"] },
  xmas: { colors: ["#d23a3a", "#2f9e55", "#f2f0ea"] }, nye: { colors: ["#f6c445", "#f2f0ea", "#e0457b", "#3b9fe0"], piece: 2 },
};
// Fixed days as 'M-D', moving ones as 'Y-M-D' (US dates); all of June is Pride. shortcut: the moving dates stop after 2030, add the next years then.
const DAYS = {
  "2-14": "valentine", "7-4": "july4", "10-31": "halloween", "11-1": "muertos", "11-2": "muertos", "12-24": "xmas", "12-25": "xmas", "12-31": "nye",
  "2026-2-17": "lunar", "2027-2-6": "lunar", "2028-1-26": "lunar", "2029-2-13": "lunar", "2030-2-3": "lunar",
  "2026-3-4": "holi", "2027-3-22": "holi", "2028-3-11": "holi", "2029-3-1": "holi", "2030-3-20": "holi",
  "2026-11-8": "diwali", "2027-10-28": "diwali", "2028-10-17": "diwali", "2029-11-5": "diwali", "2030-10-25": "diwali",
};
const BEATS = [6, 10, 8, 2, 10]; // frames per piece: its repeat length, or enough beats to look alive for the two that never repeat

// Local evenings since 1970, counted noon to noon, so one piece lasts the whole night.
export const nightOf = (d) => Math.floor((d.getTime() - d.getTimezoneOffset() * 60000 - 43200000) / 86400000);
const festOf = (night) => { // the night number's UTC calendar date is the evening's date
  const d = new Date(night * 864e5), m = d.getUTCMonth() + 1, day = d.getUTCDate();
  return FEST[DAYS[`${d.getUTCFullYear()}-${m}-${day}`] ?? DAYS[`${m}-${day}`] ?? (m === 6 ? "pride" : "")];
};
const hsl = (h, s, l) => {
  const a = (s / 100) * Math.min(l / 100, 1 - l / 100);
  const f = (n) => { const k = (n + h / 30) % 12; return Math.round(255 * (l / 100 - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))).toString(16).padStart(2, "0"); };
  return `#${f(0)}${f(8)}${f(4)}`;
};

// The night's frames, one per beat. `rows` is SCENE.crown.rows: [first cell, cells] per crown row.
// Each frame is a list of runs { row, cell, cells, color } that together cover every cell once.
export function crown(night, rows) {
  const fest = festOf(night), list = fest?.colors;
  const piece = fest?.piece ?? Math.floor(rnd(night, 71) * 5), hue = Math.floor(rnd(night, 72) * 360), range = [40, 90, 150, 360][Math.floor(rnd(night, 73) * 4)];
  return Array.from({ length: BEATS[piece] }, (_, beat) => rows.flatMap(([left, wide], row) => {
    const runs = [];
    for (let c = left; c < left + wide; c++) {
      const u = piece === 0 ? ((row + beat) % 6) / 6 : piece === 1 ? ((c + row + beat) % 10) / 10 : piece === 2 ? rnd(c * 7 + row, beat >> 1)
        : piece === 3 ? (row + beat) & 1 : 0.5 + 0.5 * Math.sin(beat / 3 + c * 0.9 + row * 0.5);
      const spark = piece === 2 && rnd(c * 7 + row, beat + 50) > 0.8;
      const color = spark && list ? "#fff6e0" : list ? list[Math.min(list.length - 1, Math.floor(u * list.length))] : hsl(Math.round(hue + range * u) % 360, 70, spark ? 88 : 62);
      const last = runs[runs.length - 1];
      if (last?.color === color) last.cells++;
      else runs.push({ row, cell: c, cells: 1, color });
    }
    return runs;
  }));
}
