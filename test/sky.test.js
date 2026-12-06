import { test } from "node:test";
import assert from "node:assert/strict";
import { lightAt, normalizeReading, fresh } from "../mods/herdr-sfmta/sky.js";
import { wall } from "./wall.js";

test("sky phase follows the clock", () => {
  assert.equal(lightAt(wall(2026, 6, 21, 12, 0)).phase, "day");
  assert.equal(lightAt(wall(2026, 6, 21, 3, 0)).phase, "night");
  // find sunset (sun crosses 1) on that day, then look 20 minutes earlier
  let m = 12 * 60;
  const at = (minute) => wall(2026, 6, 21, Math.floor(minute / 60), minute % 60);
  while (lightAt(at(m)).sun < 1) m++;
  assert.equal(lightAt(at(m - 20)).phase, "golden");
});

const obs = (p) => ({ properties: { timestamp: "2026-12-04T20:00:00Z", textDescription: "x", cloudLayers: [], presentWeather: [], visibility: { value: 16000 }, ...p } });
const wx = (...raw) => obs({ presentWeather: raw.map((rawString) => ({ rawString })) });

test("NWS observations become weather levels", () => {
  assert.equal(normalizeReading(wx("FG")).fog, 1);
  const r = normalizeReading(wx("-RA"));
  assert.equal(r.rain, 0.35);
  assert.equal(r.kind, "rain");
  assert.equal(normalizeReading(wx("DZ")).kind, "drizzle");
  const c = normalizeReading(obs({ cloudLayers: [{ amount: "BKN", base: { value: 200 } }] }));
  assert.equal(c.cloud, 0.75);
  assert.equal(c.low, 1);
  assert.equal(normalizeReading(obs({ textDescription: "", cloudLayers: [] })), null);
  assert.equal(normalizeReading({}), null);
});

test("readings go stale after three hours", () => {
  const r = normalizeReading(obs({}));
  assert.equal(fresh(r, r.observedAt + 3_600_000), r);
  assert.equal(fresh(r, r.observedAt + 3 * 3_600_000 + 1), null);
});
