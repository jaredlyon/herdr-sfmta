import { test } from "node:test";
import assert from "node:assert/strict";
import { season } from "../mods/herdr-sfmta/calendar.js";
import { wall } from "./wall.js";

test("San Francisco seasons", () => {
  const at = (y, m, d) => season(wall(y, m, d));
  assert.equal(at(2027, 2, 6), "lunar");
  assert.equal(at(2027, 2, 20), "lunar");
  assert.equal(at(2027, 2, 21), null);
  assert.equal(at(2027, 6, 15), "pride");
  assert.equal(at(2027, 10, 9), "fleetweek");
  assert.equal(at(2027, 10, 31), "halloween");
  assert.equal(at(2027, 12, 25), "winter");
  assert.equal(at(2027, 1, 1), "newyear");
  assert.equal(at(2027, 8, 1), null);
});
