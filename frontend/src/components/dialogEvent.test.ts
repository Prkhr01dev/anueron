import assert from "node:assert/strict";
import { test } from "node:test";
import { isOwnEvent } from "./dialogEvent.ts";

void test("a dialog does not close with a question drawn on top of it", () => {
  const drawer = new EventTarget();
  const question = new EventTarget();
  assert.ok(isOwnEvent({ target: question, currentTarget: question }));
  assert.ok(!isOwnEvent({ target: question, currentTarget: drawer }));
});
