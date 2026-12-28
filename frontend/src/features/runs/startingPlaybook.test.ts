import assert from "node:assert/strict";
import { test } from "node:test";
import { startingPlaybook } from "./startingPlaybook.ts";

const [orders, feedback] = [{ id: "orders" }, { id: "feedback" }];

void test("no playbook is chosen for a person who can choose between several", () => {
  assert.equal(startingPlaybook([orders, feedback], ""), undefined);
  assert.equal(startingPlaybook([orders, feedback], "gone"), undefined);
});

void test("the one that is named, or the only one, is chosen", () => {
  assert.equal(startingPlaybook([orders, feedback], "feedback"), feedback);
  assert.equal(startingPlaybook([orders], ""), orders);
});
