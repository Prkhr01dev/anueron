import assert from "node:assert/strict";
import { test } from "node:test";
import { blankOf, dayAfter, dayFrom, isDay, shapeOf } from "./json.ts";

test("a shape learns a missing part from any other example", () => {
  assert.deepEqual(
    shapeOf([
      { items: [{ quantity: null, unit_id: null }] },
      { items: [{ quantity: null }, { quantity: 4 }] },
    ]),
    { items: [{ quantity: 4, unit_id: null }] },
  );
});

test("empty lists and values that nobody gave stay unknown", () => {
  assert.deepEqual(shapeOf([{ items: [], note: null }]), { items: [], note: null });
  assert.equal(shapeOf([]), null);
});

test("a new row is empty, so no value is invented", () => {
  assert.deepEqual(blankOf({ quantity: 4, unit_id: "u1", tags: ["a"], size: { width: 2 } }), {
    quantity: null,
    unit_id: null,
    tags: [],
    size: { width: null },
  });
});

test("only a whole day is a day", () => {
  assert.ok(isDay("2026-12-27"));
  assert.ok(!isDay("2026-12-27T00:00:00Z"));
  assert.ok(!isDay("call on 2026-12-27"));
});

test("an address may hold any day the server accepts, and nothing else", () => {
  assert.equal(dayFrom("2026-12-25"), "2026-12-25");
  assert.equal(dayFrom("0202-12-25"), null);
  assert.equal(dayFrom("2026-13-40"), null);
  assert.equal(dayFrom("2026-02-31"), null);
  assert.equal(dayFrom(""), null);
});

test("the day before and after cross months and years", () => {
  assert.equal(dayAfter("2026-12-31", 1), "2027-01-01");
  assert.equal(dayAfter("2028-03-01", -1), "2028-02-29");
});
