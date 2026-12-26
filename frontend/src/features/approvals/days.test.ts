import assert from "node:assert/strict";
import { test } from "node:test";
import { byDay, dayName } from "./days.ts";

const row = (at: string) => ({ call_started_at: at, created_at: "2026-01-01T00:00:00Z" });

void test("days are those in India", () => {
  const days = byDay([
    // 1 am on 26 December in India.
    row("2026-12-25T19:30:00Z"),
    row("2026-12-25T10:00:00Z"),
    row("2026-12-25T09:00:00Z"),
  ]);
  assert.deepEqual(
    days.map(({ day, rows }) => [day, rows.length]),
    [
      ["2026-12-26", 1],
      ["2026-12-25", 2],
    ],
  );
  assert.equal(dayName("2026-12-31", "2027-01-01"), "Yesterday");
});
