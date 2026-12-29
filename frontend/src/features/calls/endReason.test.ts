import assert from "node:assert/strict";
import { test } from "node:test";
import { endReasonFrom, microphoneProblem } from "./endReason.ts";

test("only the server's own words are repeated", () => {
  assert.equal(endReasonFrom("time_limit", true), "time_limit");
  assert.equal(endReasonFrom("no_credits", false), "no_credits");
  assert.equal(endReasonFrom(undefined, true), "lost");
  assert.equal(endReasonFrom("no_microphone", false), "lost");
  assert.equal(endReasonFrom("toString", false), "lost");
});

test("a service that never answered is not one that stopped answering", () => {
  assert.equal(endReasonFrom("unavailable", false), "unavailable");
  assert.equal(endReasonFrom("unavailable", true), "dropped");
});

test("a missing or busy microphone is not one that was refused", () => {
  assert.equal(microphoneProblem(new DOMException("", "NotAllowedError")), "no_microphone");
  assert.equal(microphoneProblem(new DOMException("", "NotFoundError")), "microphone_missing");
  assert.equal(microphoneProblem(new DOMException("", "NotReadableError")), "microphone_busy");
  assert.equal(microphoneProblem(new TypeError()), "no_microphone");
});
