import assert from "node:assert/strict";
import { test } from "node:test";
import { dayRowsOf, hourAt, hoursOf, placesIn } from "./dots.ts";

const at = (iso: string) => ({ at: iso });

test("a call stands at its time in India", () => {
  assert.equal(hourAt("2026-12-28T08:00:00Z"), 13.5);
  assert.equal(hourAt("2026-12-28T18:30:00Z"), 0);
});

test("each day with a call has a row, the oldest first", () => {
  const calls = [
    at("2026-12-28T05:00:00Z"),
    at("2026-12-26T06:00:00Z"),
    at("2026-12-27T19:00:00Z"),
    at("2026-12-26T05:00:00Z"),
  ];
  assert.deepEqual(dayRowsOf(calls), [
    { day: "2026-12-26", calls: [calls[3], calls[1]] },
    { day: "2026-12-28", calls: [calls[2], calls[0]] },
  ]);
});

test("only the newest seven days are shown", () => {
  const calls = Array.from({ length: 9 }, (_, day) => at(`2026-12-${10 + day}T05:00:00Z`));
  const rows = dayRowsOf(calls);
  assert.equal(rows.length, 7);
  assert.equal(rows[0]?.day, "2026-12-12");
});

test("the hours reach around the calls, at least twelve of them and never past midnight", () => {
  assert.deepEqual(hoursOf([at("2026-12-28T04:40:00Z")]), { first: 9, last: 21 });
  assert.deepEqual(hoursOf([at("2026-12-28T18:00:00Z")]), { first: 12, last: 24 });
  assert.deepEqual(hoursOf([at("2026-12-28T00:30:00Z"), at("2026-12-28T14:30:00Z")]), {
    first: 5,
    last: 21,
  });
});

test("calls at the same time stand beside each other, inside the row", () => {
  assert.deepEqual(placesIn([50, 50, 200], 0, 200), { places: [50, 65, 200], hidden: 0 });
  assert.deepEqual(placesIn([198, 199, 200], 0, 200), { places: [170, 185, 200], hidden: 0 });
});

test("a crowded row moves them closer, and then says how many are missing", () => {
  const { places, hidden } = placesIn(Array(11).fill(50), 0, 100);
  assert.equal(hidden, 0);
  assert.equal(places.length, 11);
  assert.equal(places[10], 100);
  const full = placesIn(Array(20).fill(50), 0, 100);
  assert.equal(full.places.length, 9);
  assert.equal(full.hidden, 11);
  assert.ok((full.places.at(-1) ?? 0) <= 70);
});
