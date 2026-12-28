import assert from "node:assert/strict";
import { test } from "node:test";
import { ApiError, isSignedOut } from "../../api/errors.ts";
import { clipProblem, forVisitor, isBusy, needsLink, visitProblem, wholePage } from "./problem.ts";

const refusal = (status: number) => new ApiError("some_code", status, "The server's words");

test("a visitor without the link never signs a team member out", () => {
  for (const seen of [forVisitor, clipProblem, visitProblem]) {
    const problem = seen(refusal(401));
    assert.ok(!isSignedOut(problem));
    assert.ok(needsLink(problem));
    assert.equal(wholePage(problem)?.title, "This demo opens with a private link");
  }
});

test("a key that cannot be read is a wrong key", () => {
  assert.ok(needsLink(visitProblem(refusal(422))));
  assert.ok(!needsLink(visitProblem(refusal(500))));
});

test("a closed demo says so, and does not blame the link", () => {
  assert.equal(wholePage(forVisitor(refusal(404)))?.title, "The demo is not open right now");
  assert.equal(wholePage(refusal(500)), null);
  assert.equal(wholePage(null), null);
});

test("too many clips are told apart from too many visitors", () => {
  const problem = clipProblem(refusal(429));
  assert.ok(isBusy(problem));
  assert.match(problem.message, /^Many clips were played/);
  assert.equal(clipProblem(refusal(500)) instanceof ApiError, true);
});

test("other failures stay as they are", () => {
  const failure = refusal(503);
  assert.equal(forVisitor(failure), failure);
  assert.equal(clipProblem(failure), failure);
  assert.equal(visitProblem(failure), failure);
});
