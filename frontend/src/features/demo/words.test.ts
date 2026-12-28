import assert from "node:assert/strict";
import { test } from "node:test";
import type { Schemas } from "../../api/client.ts";
import { answerTo, byQuestion, spokenPart, summaryOf } from "./words.ts";

type Value = Schemas["DemoValue"];
type Status = Schemas["ProposalStatus"];

function valueOf(changes: Partial<Value>): Value {
  return {
    id: "1",
    question: "What do you need?",
    type: "text",
    status: "verified",
    value: "Soap",
    quotes: [],
    has_clip: false,
    ...changes,
  };
}

const line = (changes: Partial<Schemas["DemoLine"]>) =>
  valueOf({
    type: "line_items",
    value: { name: "soap", quantity: 10, unit: "packet", item: "Soap bar", ...changes },
  });

const verified = valueOf({});
const unclear = valueOf({ status: "needs_review", value: null });

/** With plain spaces, as the breaks between a number and its word are not the point here. */
function summary(values: Value[], statuses: Status[]): string {
  const requests = statuses.map((status) => ({ action: "create_order", status }));
  return summaryOf({ values, requests }).replaceAll("\u00a0", " ");
}

test("the first sentence counts every answer, also the missing ones", () => {
  assert.match(summary([], []), /^Nothing was captured from this call\./);
  assert.match(summary([verified], []), /^1 detail verified\./);
  assert.match(summary([unclear], []), /^1 detail, not verified\./);
  assert.match(summary([verified, verified], []), /^All 2 details verified\./);
  assert.match(
    summary([verified, unclear, valueOf({ status: "not_stated", value: null })], []),
    /^1 of 3 details verified\./,
  );
  assert.match(summary([unclear, unclear], []), /^0 of 2 details verified\./);
});

test("the second sentence says what waits before what was decided", () => {
  const cases: [Status[], string][] = [
    [[], "It led to no request."],
    [["ready"], "1 request waits for a person."],
    [["needs_review", "approved", "ready"], "2 requests wait for a person."],
    [["approved"], "A person approved the request."],
    [["approved", "approved"], "A person approved every request."],
    [["declined"], "A person declined the request."],
    [["declined", "declined"], "A person declined every request."],
    [["approved", "declined"], "A person decided on every request."],
  ];
  for (const [statuses, words] of cases) {
    assert.equal(summary([verified], statuses), `1 detail verified. ${words}`);
  }
});

test("only neighbours stand under one question", () => {
  const values = ["a", "a", "b", "a"].map((question, id) => valueOf({ question, id: String(id) }));
  assert.deepEqual(
    byQuestion(values).map((each) => [each.id, each.question, each.values.length]),
    [
      ["0", "a", 2],
      ["2", "b", 1],
      ["3", "a", 1],
    ],
  );
});

test("a line says what is missing in it, and never makes it up", () => {
  const cases: [Partial<Schemas["DemoLine"]>, string][] = [
    [{}, "10 packets, Soap bar"],
    [{ item: null }, "10 packets, soap"],
    [{ item: null, name: null }, "10 packets, item not clear"],
    [{ unit: null }, "10, Soap bar"],
    [{ quantity: null }, "Amount not clear, Soap bar"],
    [{ quantity: 0 }, "0 packets, Soap bar"],
  ];
  for (const [changes, text] of cases) {
    assert.deepEqual(answerTo(line(changes)), { text, isKnown: true });
  }
});

test("other answers are written as on the staff's pages", () => {
  const text = (changes: Partial<Value>) => answerTo(valueOf(changes)).text;
  assert.equal(text({ type: "date", value: "2026-12-30" }), "30 Dec 2026");
  assert.equal(text({ type: "date", value: "tomorrow" }), "tomorrow");
  // Only a question for a date can be answered with one.
  assert.equal(text({ type: "text", value: "2026-12-30" }), "2026-12-30");
  assert.equal(text({ type: "number", value: 150000 }), "1,50,000");
  assert.equal(text({ type: "number", value: 0 }), "0");
  assert.equal(text({ value: false }), "No");
  assert.equal(text({ value: "साबुन" }), "साबुन");
});

test("a missing answer says why", () => {
  const why = (status: Value["status"]) => answerTo(valueOf({ status, value: null }));
  assert.deepEqual(why("not_stated"), {
    text: "Nobody said this, so it stays empty.",
    isKnown: false,
  });
  assert.deepEqual(why("refused"), { text: "They did not want to say.", isKnown: false });
  assert.deepEqual(why("needs_review"), { text: "This was not clear.", isKnown: false });
});

test("of a line, its amount is looked for in the words", () => {
  assert.deepEqual(spokenPart(line({})), { value: 10, unit: "packet" });
  assert.deepEqual(spokenPart(line({ quantity: null })), { value: null, unit: "packet" });
  assert.deepEqual(spokenPart(valueOf({ value: "Soap" })), { value: "Soap", unit: null });
  assert.deepEqual(spokenPart(unclear), { value: null, unit: null });
});
