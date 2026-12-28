import assert from "node:assert/strict";
import { test } from "node:test";
import { arrivalText, groupAlerts } from "./words.ts";

const order = {
  action: "create_order",
  contact_name: "Sample Stores",
  status: "ready",
  summary: "Cotton towel × 20 piece",
} as const;

void test("one request says who wants what", () => {
  assert.equal(arrivalText([order], false), "Sample Stores wants Cotton towel × 20 pieces");
  const feedback = { ...order, action: "log_feedback", summary: "Too thin" };
  assert.equal(arrivalText([feedback], false), "Sample Stores: Too thin");
});

void test("what is in doubt is not said as if it were certain", () => {
  assert.equal(
    arrivalText([{ ...order, status: "needs_review" }], false),
    "Sample Stores wants Cotton towel × 20 pieces. Some details need checking.",
  );
  assert.equal(
    arrivalText([{ ...order, status: "needs_review", summary: null }], false),
    "Sample Stores: An order, nothing clear yet. Some details need checking.",
  );
});

void test("several at once become one line without names", () => {
  assert.equal(arrivalText([order, order], false), "2 new requests are waiting.");
  assert.equal(arrivalText([order, order], true), "More than 2 new requests are waiting.");
});

void test("alerts stand under today, yesterday and earlier, by the day in India", () => {
  const rows = [
    { created_at: "2026-12-27T19:00:00Z" },
    { created_at: "2026-12-27T06:00:00Z" },
    { created_at: "2026-12-20T06:00:00Z" },
    { created_at: "2026-12-18T06:00:00Z" },
  ];
  const groups = groupAlerts(rows, "2026-12-28");
  assert.deepEqual(
    groups.map(({ title, rows }) => [title, rows.length]),
    [
      ["Today", 1],
      ["Yesterday", 1],
      ["Earlier", 2],
    ],
  );
  assert.deepEqual(groupAlerts([], "2026-12-28"), []);
});
