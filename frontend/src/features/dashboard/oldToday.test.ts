import assert from "node:assert/strict";
import { test } from "node:test";
import { addressOfDay } from "./oldToday.ts";

const TODAY = "2026-12-26";

void test("an old link keeps its day and its playbook", () => {
  assert.equal(addressOfDay("", TODAY), "/dashboard?period=today");
  assert.equal(
    addressOfDay("?date=2026-12-24&playbook=p1", TODAY),
    "/dashboard?from=2026-12-24&to=2026-12-24&playbook=p1",
  );
});

void test("a day that cannot be shown becomes today", () => {
  for (const date of [TODAY, "2026-12-27", "yesterday"]) {
    assert.equal(addressOfDay(`?date=${date}`, TODAY), "/dashboard?period=today");
  }
});
