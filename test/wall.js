import { sfClock } from "../mods/herdr-sfmta/sftime.js";

export const wall = (y, m, d, h = 0, mi = 0) => {
  const c = sfClock(Date.UTC(y, m - 1, d, h + 7, mi));
  return c.hours === h && c.day === d ? c : sfClock(Date.UTC(y, m - 1, d, h + 8, mi));
};
