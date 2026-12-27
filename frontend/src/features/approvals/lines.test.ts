import assert from "node:assert/strict";
import { test } from "node:test";
import type { Schemas } from "../../api/client.ts";
import type { Json, JsonObject } from "../../json.ts";
import { draftsOf, linesOf, payloadFrom, problemsOf, type Draft } from "./lines.ts";

function said(index: number, value: Json): Schemas["CheckedValue"] {
  return {
    id: `value-${String(index)}`,
    field_key: "items",
    item_index: index,
    status: "verified",
    review_reason: null,
    value,
    quotes: [],
  };
}

const ORIGINAL = [
  { product_id: "soap", quantity: 4 },
  { product_id: "powder", quantity: null },
];
const VALUES = [
  said(1, { quantity: null, item_id: "powder" }),
  said(0, { quantity: 4, item_id: "soap" }),
  { ...said(0, "2026-12-27"), field_key: "needed_by" },
];

function lines(items: Json[]) {
  const found = linesOf({
    payload: { items },
    original_payload: { items: ORIGINAL },
    values: VALUES,
  });
  return found?.lines.map(({ evidence, before }) => [evidence?.id ?? null, before]);
}

void test("each line keeps the words that it came from", () => {
  assert.deepEqual(lines(ORIGINAL), [
    ["value-0", null],
    ["value-1", null],
  ]);
});

void test("what is not sold is no line, and the others keep their own words", () => {
  const lamp = { ...said(0, { quantity: 1, name: "lamp" }), review_reason: "no_match" as const };
  const values = [lamp, said(1, { quantity: 4, item_id: "soap" })];
  const evidenceOf = (items: JsonObject[]) =>
    linesOf({ payload: { items }, original_payload: { items }, values })?.lines.map(
      ({ evidence }) => evidence?.id,
    );
  const soap = { product_id: "soap", quantity: 4 };
  assert.deepEqual(evidenceOf([soap]), ["value-1"]);
  // A request from before still has a line for it.
  assert.deepEqual(evidenceOf([{ product_id: null, quantity: 1 }, soap]), ["value-0", "value-1"]);
  assert.deepEqual(evidenceOf([]), []);
});

void test("two lines without an item each keep their own words", () => {
  const items = [
    { product_id: null, quantity: 1 },
    { product_id: null, quantity: 2 },
  ];
  const values = [said(0, { quantity: 1 }), said(1, { quantity: 2 })];
  const found = linesOf({ payload: { items }, original_payload: { items }, values });
  assert.deepEqual(
    found?.lines.map(({ evidence }) => evidence?.id),
    ["value-0", "value-1"],
  );
});

void test("a changed line says what it was, and an added one has no words", () => {
  assert.deepEqual(
    lines([
      { product_id: "powder", quantity: 10 },
      { product_id: "liquid", quantity: 2 },
      { product_id: "soap", quantity: 4 },
    ]),
    [
      ["value-1", { amount: null }],
      [null, null],
      ["value-0", null],
    ],
  );
});

void test("another product in the same place still shows what was said there", () => {
  assert.deepEqual(
    lines([
      { product_id: "bar", quantity: 4 },
      { product_id: "powder", quantity: null },
    ]),
    [
      ["value-0", { amount: 4 }],
      ["value-1", null],
    ],
  );
});

void test("an action that is not about products has no lines", () => {
  const payload = { comment: "good" };
  assert.equal(linesOf({ payload, original_payload: payload, values: [] }), null);
});

void test("only whole amounts of a chosen product can be sent", () => {
  const draft = (amount: string, key = 0, productId = "soap"): Draft => ({
    key,
    productId,
    amount,
  });
  for (const amount of ["", "0", "-1", "1.5", "4 pieces", "1000001", "1e3"]) {
    assert.ok(problemsOf([draft(amount)], "quantity").get(0)?.amount, amount);
  }
  assert.equal(problemsOf([draft(" 12 ")], "quantity").size, 0);
  assert.equal(problemsOf([draft("−3")], "change").size, 0);
  assert.ok(problemsOf([draft("0")], "change").get(0)?.amount);
  assert.ok(problemsOf([draft("1", 0, "")], "quantity").get(0)?.product);
  const twice = problemsOf([draft("1", 0), draft("2", 1)], "quantity");
  assert.deepEqual([...twice.keys()], [1]);
});

void test("saving without a change sends the same lines", () => {
  const items = [{ product_id: "soap", change: -3 }];
  const found = linesOf({ payload: { items }, original_payload: { items }, values: [] });
  assert.ok(found);
  assert.deepEqual(payloadFrom(draftsOf(found), found.amountKey), { items });
});
