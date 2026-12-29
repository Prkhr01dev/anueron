import assert from "node:assert/strict";
import { test } from "node:test";
import { calls } from "./calls.ts";

test("a failed step says why, and what is left of the call", () => {
  assert.equal(
    calls.failed("transcribe", "sarvam_503"),
    "The transcript could not be written: Sarvam had a problem.",
  );
  for (const job of ["fetch_recording", "transcribe", "find_opt_out", "extract", "verify"]) {
    assert.ok(calls.afterFailure(job));
  }
});

test("a code is shown only when there are no words for it", () => {
  assert.equal(calls.failureCode("unexpected"), undefined);
  assert.equal(calls.failureCode("something_new"), "Code: something_new");
  assert.equal(calls.failureCode("constructor"), "Code: constructor");
});
