import assert from "node:assert/strict";
import { test } from "node:test";
import { dialNote } from "./dialNote.ts";

void test("calls in the browser are offered only while they can start", () => {
  assert.equal(dialNote({ why_not: null, calls_are_off: false }), null);
  const why_not = "No number is set up.";
  assert.match(dialNote({ why_not, calls_are_off: false }) ?? "", /^No number.*in the browser/);
  assert.equal(dialNote({ why_not, calls_are_off: true }), why_not);
});
