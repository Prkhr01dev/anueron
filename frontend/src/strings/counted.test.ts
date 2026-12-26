import assert from "node:assert/strict";
import { test } from "node:test";
import { counted, unitOf } from "./counted.ts";

void test("one is singular, and nothing is plural", () => {
  assert.equal(counted(1, "call", "calls"), "1 call");
  assert.equal(counted(0, "call", "calls"), "0 calls");
});

void test("only known units change with their number", () => {
  assert.equal(unitOf(1, "bottle"), "bottle");
  assert.equal(unitOf(3, "box"), "boxes");
  assert.equal(unitOf(3, "kg"), "kg");
  assert.equal(unitOf(3, "पैकेट"), "पैकेट");
});
