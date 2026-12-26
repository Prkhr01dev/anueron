import assert from "node:assert/strict";
import { test } from "node:test";
import { todayInIndia } from "../format.ts";
import { addressOf, between, daysOf, lengthOf, periodFrom } from "./period.ts";

const NONE = { period: "", from: "", to: "" };
const TODAY = "2026-12-25";

void test("presets end today and cross months and years", () => {
  assert.deepEqual(daysOf("today", TODAY), { first: TODAY, last: TODAY });
  assert.deepEqual(daysOf("7d", "2027-01-03"), { first: "2026-12-28", last: "2027-01-03" });
  assert.deepEqual(daysOf("30d", "2028-03-01"), { first: "2028-02-01", last: "2028-03-01" });
  assert.deepEqual(daysOf("month", "2028-02-29"), { first: "2028-02-01", last: "2028-02-29" });
});

void test("a day begins at midnight in India", () => {
  assert.equal(todayInIndia(new Date("2026-12-31T18:29:59Z")), "2026-12-31");
  assert.equal(todayInIndia(new Date("2026-12-31T18:30:00Z")), "2027-01-01");
});

void test("both ends count, also on a leap day", () => {
  assert.equal(lengthOf({ first: "2028-02-28", last: "2028-03-01" }), 3);
  assert.equal(lengthOf({ first: "2026-02-28", last: "2026-03-01" }), 2);
});

void test("the ends may be picked in either order", () => {
  assert.deepEqual(between("2026-12-20", "2026-12-18"), {
    first: "2026-12-18",
    last: "2026-12-20",
  });
  const swapped = { ...NONE, from: "2026-12-20", to: "2026-12-18" };
  assert.equal(periodFrom(swapped, TODAY).days.first, "2026-12-18");
});

void test("an address that cannot be shown gives the last seven days", () => {
  const usual = { preset: "7d", days: daysOf("7d", TODAY) };
  for (const address of [
    NONE,
    { ...NONE, period: "year" },
    { ...NONE, from: "2026-12-20" },
    { ...NONE, from: "2026-02-31", to: "2026-03-02" },
    { ...NONE, from: "2026-12-20", to: "2026-12-26" },
    { ...NONE, from: "2026-09-24", to: TODAY },
  ]) {
    assert.deepEqual(periodFrom(address, TODAY), usual);
  }
  const longest = { ...NONE, from: "2026-09-25", to: TODAY };
  assert.deepEqual(periodFrom(longest, TODAY), {
    preset: null,
    days: { first: "2026-09-25", last: TODAY },
  });
});

void test("an address gives back what was chosen", () => {
  for (const preset of ["today", "7d", "30d", "month"] as const) {
    assert.equal(periodFrom(addressOf(preset), TODAY).preset, preset);
  }
  const days = { first: "2026-12-01", last: "2026-12-02" };
  assert.deepEqual(periodFrom(addressOf(days), TODAY).days, days);
});
