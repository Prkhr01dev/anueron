import assert from "node:assert/strict";
import { test } from "node:test";
import type { Json } from "../json.ts";
import { findSpoken } from "./spoken.ts";

function marked(text: string, value: Json, unit?: string): string | null {
  const span = findSpoken(text, value, unit);
  return span && text.slice(span.from, span.to);
}

void test("a number is found as digits, in either script, and as a word", () => {
  assert.equal(marked("नहीं, 4 पीस कर दो", 4, "piece"), "4 पीस");
  assert.equal(marked("नहीं, ४ पीस कर दो", 4, "piece"), "४ पीस");
  assert.equal(marked("साबुन दस पीस भेज देना", 10, "piece"), "दस पीस");
  assert.equal(marked("Send four packets", 4, "packet"), "four packets");
});

void test("a word is underlined only where the value stands", () => {
  assert.equal(marked("14 पीस, 40 पैकेट", 4), null);
  assert.equal(marked("पाँच सौ पीस", 5), null);
  assert.equal(marked("पाँच सौ पीस", 100), null);
  assert.equal(marked("जितना हमेशा", 4), null);
  // दो is also "give".
  assert.equal(marked("भेज दो", 2), null);
  assert.equal(marked("दस पीस", null), null);
});

void test("the unit is included only when it is the value's own", () => {
  assert.equal(marked("4 बोतल दे दो", 4, "piece"), "4");
});

void test("a corrected number is found where it was said last", () => {
  const text = "4 नहीं, मतलब 4 पीस";
  assert.equal(findSpoken(text, 4, "piece")?.from, text.lastIndexOf("4"));
});

void test("a date is found by its day, if a word says that it is one", () => {
  assert.equal(marked("28 तारीख को बात करना", "2026-12-28"), "28 तारीख");
  assert.equal(marked("28 पीस भेजना", "2026-12-28"), null);
});

void test("words are found whole", () => {
  assert.equal(marked("मुझे खुशबू तेज़ लगी", "खुशबू तेज़"), "खुशबू तेज़");
  assert.equal(marked("खुशबूदार है", "खुशबू"), null);
  assert.equal(marked("anything", ""), null);
});
