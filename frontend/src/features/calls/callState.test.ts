import assert from "node:assert/strict";
import { test } from "node:test";
import { isBeingRead, isSettling, lengthOf } from "./callState.ts";

const failed_job = { kind: "transcribe", error: "transcription_failed" };

test("a call refreshes until it settles or its work has failed", () => {
  assert.ok(isSettling({ state: "in_progress", failed_job: null }));
  assert.ok(isSettling({ state: "processing", failed_job: null }));
  assert.ok(!isSettling({ state: "processing", failed_job }));
  assert.ok(!isSettling({ state: "completed", failed_job: null }));
  assert.ok(!isSettling({ state: "dial_unknown", failed_job: null }));
});

test("a completed call refreshes until its details are taken out and checked", () => {
  const call = { state: "completed", failed_job: null } as const;
  assert.ok(isBeingRead({ ...call, values: [] }));
  assert.ok(
    isBeingRead({ ...call, values: [{ review_reason: null }, { review_reason: "not_checked" }] }),
  );
  assert.ok(!isBeingRead({ ...call, values: [{ review_reason: "unclear" }] }));
  assert.ok(!isBeingRead({ ...call, failed_job, values: [] }));
});

test("a call that reached nobody has no length", () => {
  const times = { started_at: "2026-12-28T05:00:00Z", ended_at: "2026-12-28T05:01:05Z" };
  assert.equal(lengthOf({ state: "completed", ...times }), "1 min 05 s");
  assert.equal(lengthOf({ state: "not_reached", ...times }), null);
});
