import assert from "node:assert/strict";
import { test } from "node:test";
import { canPick, dayForKey, monthAfter, weeksOf, withinReach } from "./calendar.ts";

void test("a month later is the same day, or the last one there is", () => {
  assert.equal(monthAfter("2026-12-31", 1), "2027-01-31");
  assert.equal(monthAfter("2027-01-31", 1), "2027-02-28");
  assert.equal(monthAfter("2028-01-31", 1), "2028-02-29");
  assert.equal(monthAfter("2027-01-15", -1), "2026-12-15");
});

void test("a month is whole weeks from Monday", () => {
  const weeks = weeksOf("2028-02");
  assert.ok(weeks.every((week) => week.length === 7));
  assert.deepEqual(weeks.flat().filter((day) => day !== null).length, 29);
  // 1 February 2028 is a Tuesday.
  assert.equal(weeks[0]?.indexOf("2028-02-01"), 1);
  assert.equal(weeksOf("2027-02").length, 4);
});

void test("keys move by day, week, end of the week and month", () => {
  const day = "2026-12-31";
  assert.equal(dayForKey("ArrowRight", day), "2027-01-01");
  assert.equal(dayForKey("ArrowUp", day), "2026-12-24");
  assert.equal(dayForKey("Home", day), "2026-12-28");
  assert.equal(dayForKey("End", day), "2027-01-03");
  assert.equal(dayForKey("PageUp", day), "2026-11-30");
  assert.equal(dayForKey("a", day), null);
});

void test("neither future days nor more than 92 days can be picked", () => {
  const today = "2026-12-25";
  assert.ok(canPick(today, today, null));
  assert.ok(!canPick("2026-12-26", today, null));
  assert.ok(canPick("2026-09-25", today, today));
  assert.ok(!canPick("2026-09-24", today, today));
  assert.equal(withinReach("2027-01-01", today), today);
  assert.equal(withinReach("1999-12-31", today), "2000-01-01");
});
