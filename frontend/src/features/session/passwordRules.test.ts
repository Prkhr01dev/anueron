import assert from "node:assert/strict";
import { test } from "node:test";
import { brokenRules, isUnknown } from "./passwordRules.ts";

const broken = (password: string, email?: string) => [...brokenRules(password, email)];

test("nothing typed keeps no rule yet", () => {
  assert.deepEqual(broken("", "asha@example.test"), ["length", "variety", "product", "email"]);
});

test("a good password keeps every rule", () => {
  assert.deepEqual(broken("a long pass phrase", "asha@example.test"), []);
});

test("each rule is judged as the server judges it", () => {
  assert.deepEqual(broken("eleven char"), ["length"]);
  assert.deepEqual(broken("aaaaaaBBBBBBbb"), ["variety"]);
  assert.deepEqual(broken("I like Anueron a lot"), ["product"]);
  assert.deepEqual(broken("ASHA has a phrase", " Asha@example.test"), ["email"]);
  assert.deepEqual(broken("al has a long phrase", "al@example.test"), []);
});

test("without the email, its rule is neither kept nor in the way", () => {
  assert.deepEqual(broken("asha has a long phrase"), []);
  assert.ok(isUnknown("email"));
  assert.ok(isUnknown("email", " "));
  assert.ok(!isUnknown("email", "asha@example.test"));
  assert.ok(!isUnknown("length"));
});
