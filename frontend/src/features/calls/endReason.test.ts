import assert from "node:assert/strict";
import { test } from "node:test";
import { endReasonFrom } from "./endReason.ts";

test("only the server's own words are repeated", () => {
  assert.equal(endReasonFrom("time_limit"), "time_limit");
  assert.equal(endReasonFrom(undefined), "lost");
  assert.equal(endReasonFrom("no_microphone"), "lost");
  assert.equal(endReasonFrom("toString"), "lost");
});
