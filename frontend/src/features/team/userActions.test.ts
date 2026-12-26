import assert from "node:assert/strict";
import { test } from "node:test";
import { actionsFor } from "./userActions.ts";

const person = { id: "1", email: "a@example.test", name: null, is_active: true };

function changes(user: Parameters<typeof actionsFor>[0]) {
  return actionsFor(user).map((action) => action.change);
}

test("staff can swap roles or be deactivated", () => {
  assert.deepEqual(changes({ ...person, role: "manager" }), [
    { role: "owner" },
    { is_active: false },
  ]);
  assert.deepEqual(changes({ ...person, role: "owner" }), [
    { role: "manager" },
    { is_active: false },
  ]);
});

test("a demo account is never offered a staff role", () => {
  assert.deepEqual(changes({ ...person, role: "demo" }), [{ is_active: false }]);
});

test("a deactivated account can only be reactivated", () => {
  assert.deepEqual(changes({ ...person, role: "owner", is_active: false }), [{ is_active: true }]);
});
