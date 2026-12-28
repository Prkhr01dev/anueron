import assert from "node:assert/strict";
import { test } from "node:test";
import {
  bandsFor,
  heightOf,
  labelledBands,
  linePath,
  spotAfter,
  stackOf,
  ticksFor,
} from "./scale.ts";

void test("ticks are whole, round and reach the highest value", () => {
  assert.deepEqual(ticksFor(0), [0, 1]);
  assert.deepEqual(ticksFor(3), [0, 1, 2, 3]);
  assert.deepEqual(ticksFor(27), [0, 10, 20, 30]);
  assert.deepEqual(ticksFor(1000), [0, 500, 1000]);
  for (let max = 0; max < 3000; max += 7) {
    const ticks = ticksFor(max);
    assert.ok((ticks.at(-1) ?? 0) >= max && ticks.length <= 6, String(max));
    assert.ok(ticks.every(Number.isInteger), String(max));
  }
});

void test("bars stay inside their band and never get wide", () => {
  assert.equal(bandsFor(700, 7).barWidth, 24);
  const many = bandsFor(300, 92);
  assert.ok(many.barWidth < many.step && many.left(91) + many.barWidth <= 300);
});

void test("the last day always has a label", () => {
  assert.deepEqual(labelledBands(7, 100, 58), [0, 1, 2, 3, 4, 5, 6]);
  assert.deepEqual(labelledBands(7, 20, 58), [0, 3, 6]);
  assert.equal(labelledBands(92, 3, 58).at(-1), 91);
});

void test("empty parts are not stacked, and the highest one is the top", () => {
  assert.deepEqual(stackOf(["a", "b", "c"], { a: 2, b: 3, c: 0 }), [
    { key: "a", value: 2, below: 0, isTop: false },
    { key: "b", value: 3, below: 2, isTop: true },
  ]);
  assert.deepEqual(stackOf(["a"], { a: 0 }), []);
});

void test("a very small part can still be seen", () => {
  assert.equal(heightOf(1, 0.1, false), 1.5);
  assert.equal(heightOf(10, 5, false), 48);
});

void test("the line joins the middles of the bars", () => {
  const path = linePath(
    [1, 3],
    (index) => index * 10 + 5,
    (value) => 5 - value,
  );
  assert.equal(path, "M5 4L15 2");
});

test("arrow keys go along a row, and to the closest in the next one that has any", () => {
  const spots = [
    { row: 1, at: 10 },
    { row: 1, at: 12 },
    { row: 4, at: 12 },
  ];
  const [first, second, third] = spots;
  assert.ok(first && second && third);
  assert.equal(spotAfter(spots, first, "ArrowRight"), second);
  assert.equal(spotAfter(spots, second, "ArrowLeft"), first);
  assert.equal(spotAfter(spots, first, "ArrowDown"), third);
  assert.equal(spotAfter(spots, third, "ArrowUp"), second);
  assert.equal(spotAfter(spots, third, "ArrowDown"), undefined);
  assert.equal(spotAfter(spots, third, "Enter"), undefined);
});
