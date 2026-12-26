import assert from "node:assert/strict";
import { test } from "node:test";
import { samplesOf, Timeline } from "./playback.ts";

const near = (actual: number, expected: number) =>
  assert.ok(Math.abs(actual - expected) < 1e-9, `${actual} is not ${expected}`);

void test("pieces that come a little late still play without a gap", () => {
  const timeline = new Timeline();
  near(timeline.place(10, 0.1), 10.2);
  near(timeline.place(10.1, 0.1), 10.3);
  // 150 ms late, which would have been heard before.
  near(timeline.place(10.35, 0.1), 10.4);
});

void test("a connection that runs dry gets more time, up to a limit", () => {
  const timeline = new Timeline();
  timeline.place(0, 0.1);
  near(timeline.place(0.4, 0.1), 0.7);
  let now = 0.9;
  for (let late = 0; late < 10; late += 1) now = timeline.place(now, 0.1) + 0.2;
  near(timeline.place(now, 0.1), now + 0.6);
});

void test("a pause between two sentences, or an interruption, is not a slow connection", () => {
  const timeline = new Timeline();
  timeline.place(0, 0.1);
  near(timeline.place(5, 0.1), 5.2);
  timeline.clear();
  near(timeline.place(5.3, 0.1), 5.5);
});

void test("the end of the call knows how much is still to be heard", () => {
  const timeline = new Timeline();
  near(timeline.left(3), 0);
  timeline.place(3, 1);
  near(timeline.left(3.5), 0.7);
  near(timeline.left(9), 0);
});

void test("a WAV header is not played", () => {
  const text = (word: string) => new TextEncoder().encode(word);
  const format = [...text("fmt "), 2, 0, 0, 0, 1, 0];
  const data = [...text("data"), 2, 0, 0, 0, 0x00, 0x80];
  const wav = new Uint8Array([...text("RIFF"), 0, 0, 0, 0, ...text("WAVE"), ...format, ...data]);
  assert.deepEqual([...samplesOf(wav)], [-1]);
});

void test("sound is read as signed 16-bit numbers, wherever it lies in its buffer", () => {
  const bytes = new Uint8Array([9, 0x00, 0x80, 0xff, 0x7f, 0x00, 0x00, 7]);
  const samples = samplesOf(bytes.subarray(1));
  assert.equal(samples.length, 3);
  assert.equal(samples[0], -1);
  near(samples[1] ?? 0, 32_767 / 32_768);
  assert.equal(samples[2], 0);
});
