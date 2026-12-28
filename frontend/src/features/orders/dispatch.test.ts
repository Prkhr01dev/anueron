import assert from "node:assert/strict";
import { test } from "node:test";
import type { Schemas } from "../../api/client.ts";
import { howItLeft, isSaved, leavingFrom, missingIn, numbersFor } from "./dispatch.ts";

const SAVED: Schemas["DispatchDetail"] = {
  way: "vehicle",
  vehicle: "Tata Ace",
  vehicle_number: "MH 12 AB 1234",
  driver: "रमेश",
  supervisor: "Sunita",
  set_by: "Asha",
  created_at: "2026-12-28T10:00:00Z",
};

test("the dialog starts with what was saved last, and otherwise empty", () => {
  assert.equal(leavingFrom(SAVED).driver, "रमेश");
  assert.deepEqual(leavingFrom(null), {
    way: "vehicle",
    vehicle: "",
    vehicle_number: "",
    driver: "",
    supervisor: "",
  });
});

test("only what is on the screen is sent", () => {
  const typed = { ...leavingFrom(SAVED), way: "collected" as const };
  assert.deepEqual(howItLeft(typed), { way: "collected", supervisor: "Sunita" });
});

test("what was sent is known again although the server tidied it", () => {
  const typed = { ...leavingFrom(SAVED), vehicle_number: " mh 12 ab 1234", driver: "रमेश " };
  assert.ok(isSaved(SAVED, howItLeft(typed)));
  assert.ok(!isSaved(SAVED, howItLeft({ ...typed, driver: "Suresh" })));
  assert.ok(!isSaved(SAVED, howItLeft({ ...typed, way: "collected" })));
  const collected = { ...SAVED, way: "collected", vehicle: null, vehicle_number: null } as const;
  assert.ok(isSaved({ ...collected, driver: null }, { way: "collected", supervisor: "Sunita" }));
  assert.ok(!isSaved(null, howItLeft(typed)));
});

test("a known vehicle offers its own numbers", () => {
  const known = [
    { vehicle: "Tata Ace", vehicle_number: "MH 1" },
    { vehicle: "Bike", vehicle_number: "MH 2" },
  ];
  assert.deepEqual(numbersFor("Bike ", known), [known[1]]);
  assert.equal(numbersFor("Tempo", known), known);
});

test("something is missing only once the order has left", () => {
  const bills = [{ id: "b", number: "2026-27/0001", created_at: "", total_paise: 1 }];
  const left = { stage: "handed_over", dispatch: SAVED, bills } as const;
  assert.equal(missingIn(left), null);
  assert.equal(missingIn({ ...left, bills: [] }), "Bill");
  assert.equal(missingIn({ ...left, dispatch: null }), "How it left");
  assert.equal(missingIn({ ...left, dispatch: null, bills: [] }), "How it left, bill");
  assert.equal(missingIn({ stage: "ready", dispatch: null, bills: [] }), null);
});
