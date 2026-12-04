// San Francisco seasons for the scenery. Pure.

// Lunar New Year dates (month is 1-based). shortcut: table ends 2035; extend it then.
const LUNAR = { 2026: [2, 17], 2027: [2, 6], 2028: [1, 26], 2029: [2, 13], 2030: [2, 3], 2031: [1, 23], 2032: [2, 11], 2033: [1, 31], 2034: [2, 19], 2035: [2, 8] };

export function season(d) {
  const y = d.getFullYear(), m = d.getMonth() + 1, day = d.getDate();
  if ((m === 12 && day === 31) || (m === 1 && day <= 2)) return "newyear";
  const ln = LUNAR[y];
  if (ln) {
    const days = Math.round((new Date(y, m - 1, day) - new Date(y, ln[0] - 1, ln[1])) / 86_400_000);
    if (days >= 0 && days <= 14) return "lunar";
  }
  if (m === 6) return "pride";
  if (m === 10 && day >= 5 && day <= 13) return "fleetweek";
  if (m === 10 && day >= 20) return "halloween";
  if (m === 12) return "winter";
  return null;
}
