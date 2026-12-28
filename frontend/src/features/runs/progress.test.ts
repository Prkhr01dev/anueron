import assert from "node:assert/strict";
import { test } from "node:test";
import type { Schemas } from "../../api/client.ts";
import { doneIn, notReachedIn, partsOf, reachedIn, unknownIn } from "./progress.ts";

test("only people whose call is over are done", () => {
  const counts = [
    { state: null, count: 1 },
    { state: "queued", count: 2 },
    { state: "dial_unknown", count: 4 },
    { state: "processing", count: 8 },
    { state: "not_reached", count: 16 },
    { state: "cancelled", count: 32 },
  ] as const;
  assert.equal(doneIn(counts), 56);
  assert.equal(doneIn([]), 0);
});

test("somebody whose result is unknown is neither reached nor planned again", () => {
  const counts = [
    { state: "completed", count: 1 },
    { state: "ended_early", count: 2 },
    { state: "processing", count: 4 },
    { state: "not_reached", count: 8 },
    { state: "dial_unknown", count: 16 },
    { state: "cancelled", count: 32 },
    { state: null, count: 64 },
  ] as const;
  assert.equal(reachedIn(counts), 7);
  assert.equal(notReachedIn(counts), 8);
  assert.equal(unknownIn(counts), 16);
});

test("the parts of the bar are all people, in one order, and fill it", () => {
  const counts = [
    { state: null, count: 1 },
    { state: "not_reached", count: 1 },
    { state: "queued", count: 2 },
    { state: "completed", count: 496 },
    { state: "cancelled", count: 1 },
    { state: "dial_unknown", count: 1 },
  ] as const;
  const parts = partsOf(counts);
  assert.deepEqual(
    parts.map(({ state }) => state),
    ["completed", "not_reached", "queued", "dial_unknown", "cancelled", null],
  );
  assert.equal(
    parts.reduce((sum, { count }) => sum + count, 0),
    502,
  );
  const last = parts.at(-1);
  assert.ok(last && Math.abs(last.start + last.width - 100) < 1e-9);
  assert.ok(parts.every(({ width }) => width >= 1.5));
  assert.deepEqual(partsOf([]), []);
});

test("no state of a call is missing from the bar", () => {
  // The compiler makes this list complete.
  const states = Object.keys({
    queued: 1,
    cancelled: 1,
    dialing: 1,
    dial_unknown: 1,
    in_progress: 1,
    processing: 1,
    completed: 1,
    ended_early: 1,
    not_reached: 1,
  } satisfies Record<Schemas["CallState"], 1>) as Schemas["CallState"][];
  assert.equal(partsOf(states.map((state) => ({ state, count: 1 }))).length, states.length);
});
