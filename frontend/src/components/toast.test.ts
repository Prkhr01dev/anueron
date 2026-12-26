import assert from "node:assert/strict";
import { before, test } from "node:test";
import { refuse, toast, toastStore } from "./toast.ts";

before(() => {
  // The page that the words are read out in. Nothing here looks at it.
  Object.assign(globalThis, { document: { getElementById: () => null } });
});

void test("a refusal does not look as if something had worked", () => {
  toast("Saved.");
  assert.equal(toastStore.current()?.icon, "check");
  refuse("Set what is unclear first.");
  assert.equal(toastStore.current()?.text, "Set what is unclear first.");
  assert.equal(toastStore.current()?.icon, "warning");
});
