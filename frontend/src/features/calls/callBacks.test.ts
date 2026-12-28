import assert from "node:assert/strict";
import { test } from "node:test";
import { callersToCallBack } from "./callBacks.ts";

test("everybody who got no manager is named once, with the newest call", () => {
  const calls = [
    { id: "1", contact_name: "Shop A", manager_answered: null },
    { id: "2", contact_name: "Shop B", manager_answered: false },
    { id: "3", contact_name: "Shop A", manager_answered: true },
    { id: "4", contact_name: "Shop B", manager_answered: false },
    { id: "5", contact_name: "Shop C", manager_answered: false },
  ];
  assert.deepEqual(
    callersToCallBack(calls).map(({ id }) => id),
    ["2", "5"],
  );
});
