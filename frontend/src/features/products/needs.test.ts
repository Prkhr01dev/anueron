import assert from "node:assert/strict";
import { test } from "node:test";
import { sharesOf } from "./needs.ts";

test("four fit, and neither kind hides the other", () => {
  assert.deepEqual(sharesOf(0, 0), { empty: 0, soon: 0 });
  assert.deepEqual(sharesOf(9, 0), { empty: 4, soon: 0 });
  assert.deepEqual(sharesOf(0, 9), { empty: 0, soon: 4 });
  assert.deepEqual(sharesOf(9, 9), { empty: 2, soon: 2 });
  assert.deepEqual(sharesOf(9, 1), { empty: 3, soon: 1 });
  assert.deepEqual(sharesOf(1, 9), { empty: 1, soon: 3 });
});
