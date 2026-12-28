import assert from "node:assert/strict";
import { test } from "node:test";
import { estimateOf, paiseFrom } from "./money.ts";

test("an amount is read as the server reads it", () => {
  const written: [string, number | null][] = [
    ["450", 45_000],
    ["450.5", 45_050],
    [" ₹ 1,200.05 ", 120_005],
    ["Rs. 10,00,000", 100_000_000],
    ["0", 0],
    ["1000000.01", null],
    ["1.234", null],
    ["12,34", null],
    ["-1", null],
    ["४५", null],
    ["", null],
  ];
  assert.deepEqual(
    written.map(([text]) => [text, paiseFrom(text)]),
    written,
  );
});

const BILL = { lines: [{ quantity: 3, price: "12.50" }], delivery: "0.50", discount: "" };

test("the estimate is exact to the paisa", () => {
  assert.equal(estimateOf(BILL), 3_800);
  assert.equal(estimateOf({ ...BILL, discount: "37.50", delivery: "" }), 0);
  // 0.1 + 0.2 in rupees is not 0.3 in floating point.
  const lines = ["0.10", "0.20", "1.15"].map((price) => ({ quantity: 1, price }));
  assert.equal(estimateOf({ lines, delivery: "", discount: "" }), 145);
  const most = Array.from({ length: 50 }, () => ({ quantity: 1_000_000, price: "1000000" }));
  assert.equal(estimateOf({ lines: most, delivery: "0.01", discount: "" }), 5_000_000_000_000_001);
});

test("without every amount there is no estimate, and it says why", () => {
  const line = { quantity: 2, price: "10" };
  assert.equal(estimateOf({ ...BILL, lines: [line, { ...line, price: " " }] }), "price");
  assert.equal(estimateOf({ ...BILL, lines: [{ ...line, price: "0" }] }), "amount");
  assert.equal(estimateOf({ ...BILL, delivery: "ten" }), "amount");
  assert.equal(estimateOf({ ...BILL, discount: "37.51" }), "discount");
});
