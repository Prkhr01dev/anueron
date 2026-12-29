import assert from "node:assert/strict";
import { test } from "node:test";
import { strings } from "../../strings/index.ts";
import { afterCall } from "./afterCall.ts";

const { ends } = strings.calls.test;
const USED = { kind: "free", call_minutes: 2, free_calls_left: 0 } as const;
const UNUSED = { ...USED, free_calls_left: 2 };
const FULL = { kind: "full", call_minutes: 3, free_calls_left: null } as const;

test("the last free call leads to the plans and never to another call", () => {
  assert.deepEqual(afterCall("time_limit", USED), {
    sentence: "That was your last free call.",
    note: "It reached its 2 minutes, so it ended by itself. What was said is being written down.",
    next: "plans",
  });
  assert.deepEqual(afterCall("completed", USED), {
    sentence: "That was your last free call.",
    note: "What was said is being written down.",
    next: "plans",
  });
  assert.deepEqual(afterCall("lost", USED), { sentence: ends.lost, next: "plans" });
});

test("a free call that never connected can be started again", () => {
  for (const end of ["not_connected", "no_microphone", "unavailable"] as const) {
    assert.deepEqual(afterCall(end, UNUSED), { sentence: ends[end], next: "another" });
  }
});

test("with free calls left, a call that reached its limit can be followed by another", () => {
  assert.deepEqual(afterCall("time_limit", UNUSED), {
    sentence: "The call reached its 2 minutes and ended.",
    note: "What was said is being written down.",
    next: "another",
  });
});

test("a full account can go on, and hears why the call ended", () => {
  assert.deepEqual(afterCall("time_limit", FULL), {
    sentence: "The call reached its 3 minutes and ended.",
    note: "What was said is being written down.",
    next: "another",
  });
  assert.deepEqual(afterCall("completed", FULL), { sentence: ends.completed, next: "another" });
});

test("without the server's answer nothing says that the call is used", () => {
  assert.deepEqual(afterCall("completed", undefined), { sentence: ends.completed, next: null });
  assert.deepEqual(afterCall("completed", null), { sentence: ends.completed, next: "another" });
});
