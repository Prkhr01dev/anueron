import assert from "node:assert/strict";
import { test } from "node:test";
import type { Schemas } from "../../api/client.ts";
import { becameOf, newestFirst, whenOf } from "./became.ts";

const request = (id: string, call_id: string, status: Schemas["ProposalStatus"]) =>
  ({ id, call_id, status }) as Schemas["ProposalSummary"];
const CALL = { id: "c1", state: "completed", ended_at: "2026-12-26T06:00:00Z" } as const;

test("a call shows its own request, the one that waits first", () => {
  const requests = [
    request("p1", "c1", "approved"),
    request("p2", "c2", "ready"),
    request("p3", "c1", "needs_review"),
  ];
  assert.deepEqual(becameOf(CALL, requests), { kind: "request", request: requests[2], more: 1 });
});

test("requests that are not known are never taken for none", () => {
  assert.equal(becameOf(CALL, []).kind, "none");
  assert.equal(becameOf(CALL, undefined).kind, "loading");
  assert.equal(becameOf(CALL, null).kind, "unknown");
});

test("a call that has just ended is not said to have no request, because it is still read", () => {
  const minutesLater = (minutes: number) => Date.parse(CALL.ended_at) + minutes * 60_000;
  assert.equal(becameOf(CALL, [], minutesLater(2)).kind, "unknown");
  assert.equal(becameOf(CALL, [], minutesLater(11)).kind, "none");
});

test("a call that was not reached or is still read says only that", () => {
  for (const state of ["not_reached", "processing", "dial_unknown"] as const) {
    for (const requests of [[], undefined, null]) {
      assert.equal(becameOf({ ...CALL, state }, requests).kind, "not_yet");
    }
  }
});

test("the newest call comes first, with its day where there are several", () => {
  const early = { started_at: "2026-12-24T10:35:00Z", created_at: "2026-12-28T00:00:00Z" };
  const late = { started_at: null, created_at: "2026-12-28T05:03:00Z" };
  assert.deepEqual(newestFirst([early, late]), [late, early]);
  assert.equal(whenOf(late, true, "2026-12-28"), "10:33 am");
  assert.equal(whenOf(late, false, "2026-12-28"), "Today, 10:33 am");
  assert.equal(whenOf(early, false, "2026-12-28"), "24 Dec, 4:05 pm");
});
