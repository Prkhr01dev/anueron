import assert from "node:assert/strict";
import { test } from "node:test";
import { explainReason } from "./reason.ts";

test("our own code is put in plain words", () => {
  assert.equal(explainReason("no_consent"), "This person has not agreed to WhatsApp messages.");
});

test("a code we do not know is shown, never hidden or guessed", () => {
  assert.match(explainReason("whatsapp_131026"), /whatsapp_131026/);
  assert.match(explainReason("constructor"), /constructor/);
});
