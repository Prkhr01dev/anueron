import assert from "node:assert/strict";
import test from "node:test";
import { callableFirst, consentOf, mayBeCalled } from "./agreed.ts";

test("only somebody who agreed to AI calls and was not stopped may be called", () => {
  assert.equal(mayBeCalled({ consents: ["ai_call"], is_suppressed: false }), true);
  assert.equal(mayBeCalled({ consents: ["whatsapp", "public_demo"], is_suppressed: false }), false);
  assert.equal(mayBeCalled({ consents: [], is_suppressed: false }), false);
  assert.equal(mayBeCalled({ consents: ["ai_call"], is_suppressed: true }), false);
});

test("consent to WhatsApp alone never reads as consent to calls", () => {
  assert.deepEqual(consentOf({ consents: ["whatsapp"], is_suppressed: false }), {
    tone: "neutral",
    text: "Agreed to WhatsApp, not to calls",
  });
});

test("somebody who was stopped is shown as that, whatever they agreed to before", () => {
  assert.equal(
    consentOf({ consents: ["ai_call", "whatsapp"], is_suppressed: true }).tone,
    "danger",
  );
});

test("whoever may not be called comes last, and the order stays otherwise", () => {
  const people = [
    { id: "a", consents: [], is_suppressed: false },
    { id: "b", consents: ["ai_call" as const], is_suppressed: false },
    { id: "c", consents: ["ai_call" as const], is_suppressed: true },
    { id: "d", consents: ["ai_call" as const], is_suppressed: false },
  ];
  assert.deepEqual(
    callableFirst(people).map(({ id }) => id),
    ["b", "d", "a", "c"],
  );
});
