import assert from "node:assert/strict";
import { test } from "node:test";
import {
  formatAmount,
  formatChange,
  formatDate,
  formatDateTime,
  formatDuration,
  formatPaise,
  formatPosition,
  formatTime,
  humanise,
} from "./format.ts";

test("money comes from paise, with Indian grouping", () => {
  assert.equal(formatPaise(0), "₹0.00");
  assert.equal(formatPaise(5), "₹0.05");
  assert.equal(formatPaise(12_345_678), "₹1,23,456.78");
});

test("times are Indian, also when the day differs from UTC", () => {
  assert.match(formatDateTime("2026-12-25T18:29:00Z"), /^25 Dec 2026, 11:59 pm$/i);
  assert.match(formatTime("2026-12-25T18:29:00Z"), /^11:59 pm$/i);
  assert.match(formatDateTime("2026-12-25T18:30:00Z"), /^26 Dec 2026, 12:00 am$/i);
});

test("a day stays the same day", () => {
  assert.equal(formatDate("2026-12-27"), "27 Dec 2026");
});

test("lengths and positions", () => {
  assert.equal(formatDuration(59_600), "1 min");
  assert.equal(formatDuration(5_000), "5 s");
  assert.equal(formatDuration(65_000), "1 min 05 s");
  assert.equal(formatPosition(59_999), "00:59");
  assert.equal(formatPosition(83_000), "01:23");
});

test("keys read as words", () => {
  assert.equal(humanise("needed_by"), "Needed by");
  assert.equal(humanise("restock-calls"), "Restock calls");
});

test("a stock change always shows its direction", () => {
  assert.equal(formatChange(40), "+40");
  assert.equal(formatChange(-3), "−3");
});

void test("amounts take the plural of a plain unit, and of no other", () => {
  assert.equal(formatAmount(1, "piece"), "1 piece");
  assert.equal(formatAmount(4, "piece"), "4 pieces");
  assert.equal(formatAmount(2, "box"), "2 boxes");
  assert.equal(formatAmount(-3, "bottle"), "-3 bottles");
  assert.equal(formatAmount(5, "kg"), "5 kg");
  assert.equal(formatAmount(150000, "पैकेट"), "1,50,000 पैकेट");
});
