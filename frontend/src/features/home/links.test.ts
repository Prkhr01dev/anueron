import assert from "node:assert/strict";
import { test } from "node:test";
import { exportOf, screenLink } from "./links.ts";

void test("a link carries only filters that its screen knows", () => {
  const filters = { date: "2026-12-25", playbook: null, kind: "shop" as const };
  assert.equal(screenLink({ screen: "calls", filters }), "/calls?date=2026-12-25");
  assert.equal(screenLink({ screen: "contacts", filters }), "/contacts?kind=shop");
  assert.equal(screenLink({ screen: "products", filters }), "/products");
});

void test("a search never gets into an address of the app", () => {
  for (const screen of ["today", "approvals", "calls", "orders", "contacts", "products"] as const) {
    assert.ok(!screenLink({ screen, filters: { q: "Asha" } }).includes("Asha"));
  }
});

void test("a file is asked for with the filters it was offered with", () => {
  assert.deepEqual(
    exportOf({
      kind: "contacts",
      filters: { date: null, playbook: null, kind: "shop", q: "Asha" },
    }),
    { path: "/api/v1/contacts/export.xlsx", query: { kind: "shop", q: "Asha" } },
  );
});
