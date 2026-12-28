import assert from "node:assert/strict";
import { test } from "node:test";
import { nextStep, stepsFrom, type Progress } from "./setup.ts";

const NOTHING: Progress = {
  playbooks: [],
  hasContacts: false,
  hasTested: false,
  hasLaunched: false,
};
const playbook = (direction: "inbound" | "outbound", published: boolean) => ({
  id: direction,
  published_version: published ? 1 : null,
  has_draft: !published,
  spec: { direction },
});
const names = (progress: Partial<Progress>) =>
  stepsFrom({ ...NOTHING, ...progress }).map(({ name }) => name);
const next = (progress: Partial<Progress>) => nextStep(stepsFrom({ ...NOTHING, ...progress }));

void test("a new business starts with describing the job", () => {
  assert.deepEqual(names({}), ["describe", "people", "test", "launch"]);
  assert.equal(next({})?.name, "describe");
});

void test("a draft has to be published first", () => {
  const step = next({ playbooks: [playbook("outbound", false)], hasContacts: true });
  assert.deepEqual(step, { name: "publish", isDone: false, playbookId: "outbound" });
});

void test("the steps follow in order, whatever was done early", () => {
  const playbooks = [playbook("outbound", true)];
  assert.equal(next({ playbooks, hasTested: true })?.name, "people");
  assert.equal(next({ playbooks, hasContacts: true, hasTested: true })?.name, "launch");
});

void test("no step is left once real calls were made, also without a test call", () => {
  const playbooks = [playbook("outbound", true)];
  assert.equal(next({ playbooks, hasContacts: true, hasLaunched: true }), undefined);
});

void test("a job that only answers calls needs nobody to call", () => {
  const playbooks = [playbook("inbound", true)];
  assert.deepEqual(names({ playbooks }), ["describe", "test", "answer"]);
  assert.ok(names({ playbooks: [...playbooks, playbook("outbound", true)] }).includes("people"));
});
