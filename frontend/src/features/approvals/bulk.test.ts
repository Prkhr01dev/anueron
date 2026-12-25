import assert from "node:assert/strict";
import { test } from "node:test";
import { ApiError } from "../../api/errors.ts";
import { decideEach, reasonToLeaveOut, type Checked, type Outcome } from "./bulk.ts";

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
