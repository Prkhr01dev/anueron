import assert from "node:assert/strict";
import { test } from "node:test";
import { ApiError } from "../../api/errors.ts";
import { withQuestionNumbers } from "./refusal.ts";

function shown(message: string): string | undefined {
  return withQuestionNumbers(new ApiError("invalid_input", 422, message))?.message;
}

test("a refusal names the question by the number on the form", () => {
  assert.equal(
    shown("spec.fields.0.number: min must be less than max; spec.fields.9.choice.options: too few"),
    "Question 1: min must be less than max; Question 10.options: too few",
  );
});

test("other refusals stay as they are", () => {
  assert.equal(shown("spec.goal: is too long"), "spec.goal: is too long");
  assert.equal(withQuestionNumbers(null), null);
});
