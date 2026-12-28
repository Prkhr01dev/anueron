import assert from "node:assert/strict";
import { test } from "node:test";
import {
  errorFrom,
  isApiError,
  isOutcomeUnknown,
  isSignedOut,
  isWorthRetrying,
  noAnswer,
  UNREADABLE,
} from "./errors.ts";

const body = (code: string) => ({ error: { code, message: "What to do", request_id: "r1" } });

test("the server's own code, message and request ID are kept", () => {
  const error = errorFrom(409, body("stale_version"), false);
  assert.ok(isApiError(error, "stale_version"));
  assert.deepEqual([error.message, error.status, error.requestId], ["What to do", 409, "r1"]);
});

test("anything else is reported without guessing", () => {
  for (const other of [null, "Bad gateway", {}, { error: "no" }, { error: { code: 5 } }]) {
    const error = errorFrom(502, other, false);
    assert.ok(isApiError(error, UNREADABLE));
    assert.equal(error.requestId, undefined);
  }
});

test("only 401 signs a person out", () => {
  assert.ok(isSignedOut(errorFrom(401, body("unauthenticated"), false)));
  assert.ok(!isSignedOut(errorFrom(403, body("forbidden"), false)));
  assert.ok(!isSignedOut(new Error("401")));
});

test("only a failed or silent server is worth asking again", () => {
  assert.ok(isWorthRetrying(noAnswer(false)));
  assert.ok(isWorthRetrying(errorFrom(503, null, false)));
  assert.ok(!isWorthRetrying(errorFrom(409, body("conflict"), false)));
  assert.ok(!isWorthRetrying(errorFrom(429, body("rate_limited"), false)));
});

test("an unanswered change says that its outcome is unknown", () => {
  const unknown = /may or may not have been saved/;
  assert.match(noAnswer(true).message, unknown);
  assert.match(errorFrom(500, body("internal"), true).message, unknown);
  assert.match(errorFrom(502, null, true).message, unknown);
  assert.match(errorFrom(200, null, true).message, unknown);
  assert.equal(errorFrom(409, body("conflict"), true).message, "What to do");
  assert.equal(errorFrom(500, body("internal"), false).message, "What to do");
});

test("a change is unknown unless somebody surely refused it", () => {
  assert.ok(isOutcomeUnknown(noAnswer(true)));
  assert.ok(isOutcomeUnknown(errorFrom(500, body("internal"), true)));
  assert.ok(isOutcomeUnknown(errorFrom(200, null, true)));
  assert.ok(!isOutcomeUnknown(errorFrom(409, body("stale_version"), true)));
  assert.ok(!isOutcomeUnknown(errorFrom(503, body("unavailable"), true)));
  assert.ok(!isOutcomeUnknown(null));
});

test("a change that the server could not even begin says why", () => {
  const body = {
    error: { code: "unavailable", message: "The limit is reached.", request_id: "a" },
  };
  assert.equal(errorFrom(503, body, true).message, "The limit is reached.");
});
