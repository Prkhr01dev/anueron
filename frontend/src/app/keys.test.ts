import assert from "node:assert/strict";
import { test } from "node:test";
import { createKeyReader, type Keys, type Press } from "./keys.ts";

function reader(...layers: Keys[]) {
  const read = createKeyReader(layers.map((current) => ({ current })));
  return (key: string, press: Partial<Press> = {}) =>
    read({ key, at: 0, hasModifier: false, hasShift: false, ...press });
}

const one = () => undefined;
const two = () => undefined;

void test("a key finds its action, whatever Caps Lock says", () => {
  const press = reader({ a: one, " ": two, ArrowDown: one });
  assert.equal(press("a"), one);
  assert.equal(press("A"), one);
  assert.equal(press(" "), two);
  assert.equal(press("ArrowDown"), one);
  assert.equal(press("b"), undefined);
});

void test("a shortcut of the browser is left alone", () => {
  const press = reader({ a: one, "?": two });
  assert.equal(press("a", { hasModifier: true }), undefined);
  assert.equal(press("A", { hasShift: true }), undefined);
  assert.equal(press("?", { hasShift: true }), two);
});

void test("two keys in a row are one shortcut, if the second comes soon", () => {
  const press = reader({ "g h": one, h: two });
  assert.equal(press("g", { at: 0 }), undefined);
  assert.equal(press("h", { at: 500 }), one);
  assert.equal(press("h", { at: 600 }), two);
  press("g", { at: 1000 });
  assert.equal(press("h", { at: 2000 }), two);
});

void test("the last layer answers first", () => {
  const press = reader({ a: one, j: one }, { a: two });
  assert.equal(press("a"), two);
  assert.equal(press("j"), one);
});
