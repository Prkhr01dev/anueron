import assert from "node:assert/strict";
import { test } from "node:test";
import { summaryOf } from "./summary.ts";

void test("a call-back says its day in words", () => {
  const asked = { action: "request_callback", summary: "28-12-2026" };
  assert.equal(summaryOf(asked), "Call back on 28 Dec");
});

void test("units are plural, and other numbers are left alone", () => {
  const order = { action: "create_order", summary: "Pad no. 1 4 piece, Soap 500 g 1 bottle" };
  assert.equal(summaryOf(order), "Pad no. 1 4 pieces, Soap 500 g 1 bottle");
  const comment = { action: "log_feedback", summary: "Send 4 piece" };
  assert.equal(summaryOf(comment), "Send 4 piece");
});

void test("an incomplete order says what is unclear", () => {
  assert.equal(summaryOf({ action: "create_order", summary: null }), "An order, nothing clear yet");
  assert.equal(
    summaryOf({ action: "request_callback", summary: null }),
    "Note a call back, details unclear",
  );
});
