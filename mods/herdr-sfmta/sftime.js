// San Francisco wall-clock time for any instant, by the US rule in force since 2007: daylight time from
// 10:00 UTC on the second Sunday of March to 09:00 UTC on the first Sunday of November. No Intl.
export function sfClock(ms) {
  const utcYear = new Date(ms).getUTCFullYear();
  const marchSunday = 8 + (7 - new Date(Date.UTC(utcYear, 2, 1)).getUTCDay()) % 7;
  const novemberSunday = 1 + (7 - new Date(Date.UTC(utcYear, 10, 1)).getUTCDay()) % 7;
  const dst = ms >= Date.UTC(utcYear, 2, marchSunday, 10) && ms < Date.UTC(utcYear, 10, novemberSunday, 9);
  const offset = dst ? -7 : -8;
  const d = new Date(ms + offset * 3_600_000);
  const year = d.getUTCFullYear(), month = d.getUTCMonth() + 1, day = d.getUTCDate();
  return {
    ms, offset, dst, year, month, day,
    hours: d.getUTCHours(), minutes: d.getUTCMinutes(), seconds: d.getUTCSeconds(),
    dayOfYear: Math.floor((Date.UTC(year, month - 1, day) - Date.UTC(year, 0, 0)) / 86_400_000),
  };
}
