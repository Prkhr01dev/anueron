import assert from "node:assert/strict";
import { test } from "node:test";
import { doneIn } from "./progress.ts";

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
