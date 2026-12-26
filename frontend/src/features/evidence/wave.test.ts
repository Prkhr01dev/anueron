import assert from "node:assert/strict";
import { test } from "node:test";
import { peaksOf } from "./wave.ts";

void test("each bar is the loudest moment of its part, on any channel", () => {
  const agent = Float32Array.from([0.5, 0, 0, 0]);
  const caller = Float32Array.from([0, 0, -0.25, 0]);
  assert.deepEqual(peaksOf([agent, caller], 4), [1, 0, 0.5, 0]);
  assert.deepEqual(peaksOf([agent, caller], 2), [1, 0.5]);
});

void test("silence stays flat", () => {
  assert.deepEqual(peaksOf([Float32Array.from([0, 0.001, 0, 0])], 2), [0, 0]);
  assert.deepEqual(peaksOf([], 2), [0, 0]);
});

void test("more bars than samples repeat them", () => {
  assert.deepEqual(peaksOf([Float32Array.from([1, 0.5])], 4), [1, 1, 0.5, 0.5]);
});
