import assert from "node:assert/strict";
import { test } from "node:test";
import { goToProblem } from "./goToProblem.ts";

/** What a form with these parts does, without a browser. */
function doneIn(parts: { refused: boolean; notice: boolean }): string[] {
  const done: string[] = [];
  const field = { focus: () => done.push("focus") };
  const notice = { scrollIntoView: () => done.push("show notice") };
  const form = { querySelector: () => (parts.notice ? notice : null) };
  const fields = { querySelector: () => (parts.refused ? field : null), closest: () => form };
  goToProblem(fields);
  return done;
}

test("a refused field gets the focus, and otherwise the notice comes into sight", () => {
  assert.deepEqual(doneIn({ refused: true, notice: true }), ["focus"]);
  assert.deepEqual(doneIn({ refused: false, notice: true }), ["show notice"]);
  assert.deepEqual(doneIn({ refused: false, notice: false }), []);
});
