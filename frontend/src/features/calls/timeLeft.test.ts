import assert from "node:assert/strict";
import { test } from "node:test";
import { strings } from "../../strings/index.ts";
import { clockTime, secondsLeft } from "./timeLeft.ts";

test("the clock counts down from the limit and stops at zero", () => {
  assert.equal(clockTime(secondsLeft(3, 0)), "3:00");
  assert.equal(clockTime(secondsLeft(2, 36)), "1:24");
  assert.equal(clockTime(secondsLeft(2, 115)), "0:05");
  assert.equal(clockTime(secondsLeft(2, 121)), "0:00");
});

test("one second is singular", () => {
  assert.equal(strings.calls.test.endsIn(18), "The call ends by itself in 18 seconds.");
  assert.equal(strings.calls.test.endsIn(1), "The call ends by itself in 1 second.");
});
