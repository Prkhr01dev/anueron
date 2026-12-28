import assert from "node:assert/strict";
import { test } from "node:test";
import { sharingState } from "./sharing.ts";

test("a shared call can always be taken back, whatever has changed since", () => {
  assert.equal(sharingState({ is_shared: true, why_not: null }), "shown");
  for (const why_not of ["no_demo", "erased", "may_name_an_address"] as const) {
    assert.equal(sharingState({ is_shared: true, why_not }), "marked");
  }
});

test("a business without a demo hears nothing of it", () => {
  assert.equal(sharingState({ is_shared: false, why_not: "no_demo" }), "none");
  assert.equal(sharingState({ is_shared: false, why_not: "no_contact" }), "private");
  assert.equal(sharingState({ is_shared: false, why_not: null }), "private");
});
