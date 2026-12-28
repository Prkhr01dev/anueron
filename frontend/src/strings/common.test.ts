import assert from "node:assert/strict";
import { test } from "node:test";
import { actionName } from "./common.ts";

test("an action without a name of its own is still named", () => {
  assert.equal(actionName("log_feedback"), "Save feedback");
  assert.equal(actionName("book_visit"), "Book visit");
  assert.equal(actionName("constructor"), "Constructor");
});
