import assert from "node:assert/strict";
import { test } from "node:test";
import { byDueDay, dueGroupOf, dueOf } from "./due.ts";

const TODAY = "2027-01-01";

function wordsFor(needed_by: string | null, changes = {}) {
  const order = { needed_by, needed_by_unclear: false, stage: "to_prepare" as const, ...changes };
  const { kind, text } = dueOf(order, TODAY);
  return [kind, text];
}

void test("an order that is not handed over says how late or near it is", () => {
  assert.deepEqual(wordsFor("2026-12-25"), ["late", "Late, was due 25 Dec"]);
  assert.deepEqual(wordsFor("2026-12-31"), ["late", "Late, was due yesterday"]);
  assert.deepEqual(wordsFor(TODAY, { stage: "ready" }), ["today", "Due today"]);
  assert.deepEqual(wordsFor("2027-01-02"), ["later", "Due tomorrow"]);
  assert.deepEqual(wordsFor("2027-01-05"), ["later", "Due 5 Jan"]);
});

void test("an order that was handed over is not late", () => {
  assert.deepEqual(wordsFor("2026-12-25", { stage: "handed_over" }), ["past", "Was due 25 Dec"]);
});

void test("without a checked day it says why", () => {
  assert.deepEqual(wordsFor(null), ["none", "No day given"]);
  assert.deepEqual(wordsFor(null, { needed_by_unclear: true }), ["unclear", "Day unclear"]);
});

void test("late orders come first and those without a day last, each under its own heading", () => {
  const orderFor = (needed_by: string | null, needed_by_unclear = false) => ({
    needed_by,
    needed_by_unclear,
    stage: "to_prepare" as const,
  });
  const sorted = byDueDay([
    orderFor(null),
    orderFor("2027-01-05"),
    orderFor(null, true),
    orderFor(TODAY),
    orderFor("2026-12-31"),
    orderFor("2027-01-02"),
    orderFor("2026-12-25"),
  ]);
  assert.deepEqual(
    sorted.map((order) => dueGroupOf(order, TODAY)),
    ["Late", "Late", "Today", "Tomorrow", "5 Jan", "Day unclear", "No day given"],
  );
  assert.equal(sorted[0]?.needed_by, "2026-12-25");
});
