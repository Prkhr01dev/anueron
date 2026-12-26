import assert from "node:assert/strict";
import { test } from "node:test";
import type { Schemas } from "../../api/client.ts";
import { draftStateOf, isSame } from "./draftState.ts";

const spec = (goal: string) => ({ goal, fields: [{ key: "a" }] }) as unknown as Spec;
type Spec = Schemas["PlaybookSpec-Output"];
const version = (number: number, goal: string, published_at: string | null, revision = 1) => ({
  version: number,
  revision,
  published_at,
  spoken_opening: "",
  spec: spec(goal),
});
const card = (goal: string, based_on: { version: number; revision: number } | null = null) => ({
  spec: spec(goal),
  based_on,
});

void test("equal whatever the order of the keys, but not of a list", () => {
  assert.ok(isSame({ a: 1, b: [1, { c: null }] }, { b: [1, { c: null }], a: 1 }));
  assert.ok(!isSame([1, 2], [2, 1]));
  assert.ok(!isSame({ a: undefined }, { b: undefined }));
  assert.ok(!isSame([], {}));
  assert.ok(!isSame(null, {}));
});

void test("the state comes from what is saved", () => {
  assert.equal(draftStateOf(card("x"), undefined).name, "new");
  assert.equal(draftStateOf(card("x"), [version(1, "x", null)]).name, "saved");
  assert.equal(draftStateOf(card("x"), [version(1, "x", "2026-12-25")]).name, "published");
});

void test("a playbook that has moved on is never overwritten", () => {
  const saved = [version(2, "y", null, 3)];
  assert.equal(draftStateOf(card("x"), saved).name, "changed");
  assert.equal(draftStateOf(card("x", { version: 2, revision: 2 }), saved).name, "changed");
  assert.equal(draftStateOf(card("x", { version: 2, revision: 3 }), saved).name, "new");
});
