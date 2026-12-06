import { test } from "node:test";
import assert from "node:assert/strict";
import { sfClock } from "../mods/herdr-sfmta/sftime.js";

test("daylight time starts at 10:00 UTC on March's second Sunday", () => {
  const before = sfClock(Date.UTC(2026, 2, 8, 9, 59));
  assert.equal(before.offset, -8);
  assert.equal(before.dst, false);
  assert.equal(before.hours, 1);
  assert.equal(before.minutes, 59);
  const after = sfClock(Date.UTC(2026, 2, 8, 10, 0));
  assert.equal(after.offset, -7);
  assert.equal(after.dst, true);
  assert.equal(after.hours, 3);
  assert.equal(after.minutes, 0);
});

test("standard time starts at 09:00 UTC on November's first Sunday", () => {
  const before = sfClock(Date.UTC(2026, 10, 1, 8, 59));
  assert.equal(before.offset, -7);
  assert.equal(before.dst, true);
  assert.equal(before.hours, 1);
  assert.equal(before.minutes, 59);
  const after = sfClock(Date.UTC(2026, 10, 1, 9, 0));
  assert.equal(after.offset, -8);
  assert.equal(after.dst, false);
  assert.equal(after.hours, 1);
  assert.equal(after.minutes, 0);
});

test("the date and day of year follow San Francisco across UTC New Year", () => {
  const ms = Date.UTC(2027, 0, 1, 7, 59);
  assert.deepEqual(sfClock(ms), {
    ms, offset: -8, dst: false, year: 2026, month: 12, day: 31,
    hours: 23, minutes: 59, seconds: 0, dayOfYear: 365,
  });
});
