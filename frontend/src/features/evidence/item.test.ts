import assert from "node:assert/strict";
import { test } from "node:test";
import type { Json } from "../../json.ts";
import { itemWords } from "./item.ts";

test("an item reads as one line", () => {
  const soap = { name: "Soap bar", item: "Soap bar", quantity: 4, unit: "piece", item_id: "1" };
  assert.deepEqual(itemWords(soap), { title: "4 pieces of Soap bar", heard: null });
  assert.equal(itemWords({ ...soap, quantity: 1 })?.title, "1 piece of Soap bar");
  assert.equal(itemWords({ ...soap, name: "SOAP BAR" })?.heard, null);
});

test("what is not known is said, and never guessed", () => {
  const liquid = { name: "बर्तन वाला लिक्विड", item: "Dish liquid 500 ml", unit: "bottle" };
  assert.deepEqual(itemWords({ ...liquid, quantity: null }), {
    title: "Dish liquid 500 ml, unclear amount",
    heard: "बर्तन वाला लिक्विड",
  });
  assert.equal(itemWords(liquid)?.title, "Dish liquid 500 ml, unclear amount");
  assert.deepEqual(itemWords({ name: "lamp", item: null, quantity: 2, unit: null }), {
    title: "2 of lamp",
    heard: null,
  });
  assert.equal(
    itemWords({ name: null, quantity: 2, unit: "box" })?.title,
    "2 boxes of an unclear item",
  );
  assert.equal(itemWords({ name: null, quantity: null })?.title, "An unclear item, unclear amount");
});

test("any other value keeps its own view", () => {
  const others: Json[] = [
    null,
    4,
    "2026-12-30",
    ["Soap bar"],
    { quantity: 4 },
    { name: "Asha", colour: "red" },
    { name: "Soap bar", quantity: "four" },
  ];
  for (const value of others) assert.equal(itemWords(value), null);
});
