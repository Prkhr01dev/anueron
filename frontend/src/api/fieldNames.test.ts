import assert from "node:assert/strict";
import { test } from "node:test";
import { errorFrom } from "./errors.ts";
import { problemOf, problemsIn, withFieldNames } from "./fieldNames.ts";

void test("a refusal names each field as the page does", () => {
  assert.equal(
    withFieldNames("q: must have at most 100 characters"),
    "Search: must have at most 100 characters",
  );
  assert.equal(
    withFieldNames("spec.business_name: must not contain punctuation; message: is too long"),
    "Business name: must not contain punctuation; Your message: is too long",
  );
  assert.equal(
    withFieldNames("spec.hand_over_when.2: must be a single line"),
    "Hand over to a person when, line 3: must be a single line",
  );
});

void test("a question has the number it has on the form", () => {
  assert.equal(
    withFieldNames(
      "spec.fields.0.number: min must be less than max; fields.9.choice.options: too few",
    ),
    "Question 1: min must be less than max; Question 10, Options: too few",
  );
});

void test("what it does not know stays as it is", () => {
  assert.equal(withFieldNames("notify.0.on: is wrong"), "notify.0.on: is wrong");
  assert.equal(withFieldNames("Soap bar: only 2 left."), "Soap bar: only 2 left.");
});

void test("each problem can be shown beside its field", () => {
  const address = "must not contain a web address; put a space after a full stop";
  const problems = problemsIn(
    `spec.goal: ${address}; spec.hand_over_when.1: must not be empty; spec.fields.2.text.ask: is required`,
  );
  assert.equal(problemOf(problems, "goal"), `M${address.slice(1)}.`);
  assert.equal(problemOf(problems, "hand_over_when"), "Line 2: must not be empty.");
  assert.equal(problemOf(problems, "fields.2.ask"), "Is required.");
  assert.equal(problemOf(problems, "name"), undefined);
});

void test("only refused input is about fields", () => {
  const refusal = (code: string, status: number) =>
    errorFrom(status, { error: { code, message: "name: is wrong", request_id: "r" } }, true);
  const input = refusal("invalid_input", 422);
  assert.deepEqual(
    [input.message, [...input.problems]],
    ["Name: is wrong", [["name", "is wrong"]]],
  );
  const other = refusal("conflict", 409);
  assert.deepEqual([other.message, other.problems.size], ["name: is wrong", 0]);
});
