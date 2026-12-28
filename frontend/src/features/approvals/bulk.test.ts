import assert from "node:assert/strict";
import { test } from "node:test";
import { ApiError } from "../../api/errors.ts";
import {
  joinEqual,
  canApprove,
  canSelect,
  decideEach,
  reasonToLeaveOut,
  shortText,
  summaryOfAll,
  totalsOf,
  warningsOf,
  type Checked,
  type Outcome,
} from "./bulk.ts";

const READY: Checked = {
  status: "ready",
  approver: "manager",
  warnings: [],
  preview: { effects: [], warnings: [] },
};

test("only what this person may decide, without a warning, is approved together", () => {
  const duplicate = { ...READY, preview: { effects: [], warnings: ["Possible duplicate"] } };
  assert.equal(reasonToLeaveOut(READY, "approved", "manager"), null);
  assert.equal(reasonToLeaveOut(duplicate, "approved", "owner"), "Possible duplicate");
  assert.equal(reasonToLeaveOut(duplicate, "declined", "owner"), null);
  assert.ok(reasonToLeaveOut({ ...READY, approver: "owner" }, "approved", "manager"));
  assert.ok(reasonToLeaveOut({ ...READY, status: "needs_review" }, "approved", "owner"));
  assert.ok(reasonToLeaveOut({ ...READY, status: "approved" }, "declined", "owner"));
});

async function decide(
  answers: Record<string, Error | null>,
  signal = new AbortController().signal,
) {
  const sent: string[] = [];
  const states = new Map<string, Outcome["state"]>();
  await decideEach(
    Object.keys(answers).map((id) => ({ id })),
    ({ id }) => {
      sent.push(id);
      const error = answers[id];
      return error ? Promise.reject(error) : Promise.resolve();
    },
    (id, { state }) => states.set(id, state),
    signal,
  );
  return { sent: sent.join(""), states: [...states.values()] };
}

test("a refusal does not stop the others", async () => {
  const { sent, states } = await decide({
    a: null,
    b: new ApiError("stale_version", 409, ""),
    c: null,
  });
  assert.equal(sent, "abc");
  assert.deepEqual(states, ["done", "refused", "done"]);
});

test("an unknown result stops the rest, and nothing is sent twice", async () => {
  for (const error of [new ApiError("no_answer", 0, ""), new ApiError("internal", 500, "")]) {
    const { sent, states } = await decide({ a: null, b: error, c: null });
    assert.equal(sent, "ab");
    assert.deepEqual(states, ["done", "unknown", "not_sent"]);
  }
});

test("nothing is sent after the page was left", async () => {
  const { sent, states } = await decide({ a: null }, AbortSignal.abort());
  assert.equal(sent, "");
  assert.deepEqual(states, ["not_sent"]);
});

test("whoever left learns of every part, also what failed", () => {
  const outcomes = (["done", "done", "refused", "unknown", "not_sent"] as const).map((state) => ({
    state,
  }));
  assert.equal(
    summaryOfAll("approved", outcomes),
    "2 requests approved. 1 not done. 1 not known, so check before you try again. 1 not sent.",
  );
  assert.equal(
    summaryOfAll("declined", [{ state: "refused" }]),
    "0 requests declined. 1 not done.",
  );
});

test("only open requests that this person may decide can be picked", () => {
  assert.ok(canSelect("manager", READY));
  assert.ok(canSelect("manager", { ...READY, status: "needs_review" }));
  assert.ok(!canSelect("manager", { ...READY, approver: "owner" }));
  assert.ok(!canSelect("owner", { ...READY, status: "declined" }));
});

test("the stock after several requests is that of all of them together", () => {
  const takes = (label: string, after: number) => ({
    preview: {
      effects: [{ item_id: label, label, unit: "piece", before: 10, after }],
      warnings: [],
    },
  });
  const totals = totalsOf([
    takes("Soap", 4),
    takes("Brush", 9),
    takes("Soap", 3),
    { preview: null },
  ]);
  assert.deepEqual(
    totals.map(({ label, after }) => [label, after]),
    [
      ["Soap", -3],
      ["Brush", 9],
    ],
  );
});

const effect = (label: string, before: number, after: number) => ({
  item_id: label,
  label,
  unit: "bottle",
  before,
  after,
});
const SHORTAGE = "Dish liquid: only 3 bottle available.";
const SHORT: Checked = {
  ...READY,
  preview: {
    effects: [effect("Soap", 10, 0), effect("Dish liquid", 3, -9)],
    warnings: [SHORTAGE, "Possible duplicate"],
  },
};

test("too little stock cannot be approved, and says how much was asked", () => {
  assert.ok(canApprove("manager", READY, false));
  assert.ok(!canApprove("owner", SHORT, false));
  assert.equal(shortText(READY), null);
  assert.equal(shortText(SHORT), "12 asked, 3 in stock");
  assert.equal(reasonToLeaveOut(SHORT, "approved", "owner"), "12 asked, 3 in stock");
  assert.equal(reasonToLeaveOut(SHORT, "declined", "owner"), null);
  const two = [effect("Dish liquid", 3, -9), effect("Brush", 0, -1)];
  assert.equal(shortText({ preview: { effects: two, warnings: [] } }), "2 products are short");
});

test("the server's sentence about stock is not shown a second time", () => {
  assert.deepEqual(warningsOf(SHORT), ["Possible duplicate"]);
});

test("nothing is approved from data that may be old, or without the right", () => {
  assert.ok(!canApprove("owner", READY, true));
  assert.ok(!canApprove("manager", { ...READY, approver: "owner" }, false));
  assert.ok(!canApprove("owner", { ...READY, status: "needs_review" }, false));
});

test("equal reasons are said once, with the names of all that they are about", () => {
  assert.deepEqual(joinEqual(["Saree: Listen.", "Towel: Listen.", "Lamp: Choose.", "Duplicate"]), [
    "Saree and Towel: Listen.",
    "Lamp: Choose.",
    "Duplicate",
  ]);
  assert.deepEqual(joinEqual([]), []);
});
