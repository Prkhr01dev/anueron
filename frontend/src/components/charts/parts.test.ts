import assert from "node:assert/strict";
import { test } from "node:test";
import { sharesOf } from "./parts.ts";

test("the parts of a bar follow each other and fill it", () => {
  assert.deepEqual(
    sharesOf([
      { look: "waiting", count: 3 },
      { look: "ended_early", count: 0 },
      { look: "approved", count: 1 },
    ]),
    [
      { look: "waiting", start: 0, width: 75 },
      { look: "approved", start: 75, width: 25 },
    ],
  );
});

test("what is not counted stays free", () => {
  assert.deepEqual(sharesOf([{ look: "completed", count: 5 }], 50), [
    { look: "completed", start: 0, width: 10 },
  ]);
});

test("one of many can still be seen, and the bar stays full", () => {
  const [large, small] = sharesOf([
    { look: "completed", count: 499 },
    { look: "not_reached", count: 1 },
  ]);
  assert.equal(small?.width, 2);
  assert.equal(Math.round((large?.width ?? 0) + 2), 100);
});

test("nothing has no parts", () => {
  assert.deepEqual(sharesOf([{ look: "completed", count: 0 }]), []);
});
