import assert from "node:assert/strict";
import test from "node:test";
import { daysOfRound } from "./roundDays.ts";

const created_at = "2026-12-20T19:30:00Z";

test("a round's days are those in India, up to a week and never after today", () => {
  const run = { created_at, stopped_at: null };
  assert.deepEqual(daysOfRound(run, "2026-12-28"), { first: "2026-12-21", last: "2026-12-27" });
  assert.deepEqual(daysOfRound(run, "2026-12-22"), { first: "2026-12-21", last: "2026-12-22" });
});

test("a stopped round ends on the day that it was stopped", () => {
  const run = { created_at, stopped_at: "2026-12-22T06:00:00Z" };
  assert.deepEqual(daysOfRound(run, "2026-12-28"), { first: "2026-12-21", last: "2026-12-22" });
});
