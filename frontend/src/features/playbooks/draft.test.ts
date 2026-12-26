import assert from "node:assert/strict";
import { test } from "node:test";
import { draftFrom, isChanged, specFrom, withNewQuestion, type Spec } from "./draft.ts";

const SPEC: Spec = {
  key: "visit-booking",
  name: "Visit booking",
  business_name: "अन्यूरॉन",
  direction: "inbound",
  goal: "Book a visit.",
  languages: ["hi-IN", "en-IN"],
  opening: "नमस्ते।",
  hand_over_when: ["The caller asks for a person", "The caller is upset"],
  fields: [
    { key: "note", ask: "Anything else?", required: false, type: "text", max_length: 300 },
    { key: "score", ask: "From 0 to 5?", required: true, type: "number", min: 0, max: 5.5 },
    { key: "slot", ask: "When?", required: false, type: "choice", options: ["Morning", "शाम"] },
    { key: "day", ask: "Which day?", required: true, type: "date", within_days: 30 },
    {
      key: "items",
      ask: "What?",
      required: true,
      type: "line_items",
      max_items: 7,
      max_quantity: 50,
    },
  ],
  actions: [
    { use: "request_callback", from: "day", approve: "manager" },
    { use: "create_order", from: "items", approve: "owner" },
  ],
  notify: [{ on: "order.approved", to: ["owner", "contact"], template: "order_confirmed" }],
};

test("opening and saving without a change sends exactly the same playbook", () => {
  assert.deepEqual(specFrom(SPEC.key, draftFrom(SPEC)), SPEC);
});

test("an action follows its question when the question's key changes", () => {
  const draft = draftFrom(SPEC);
  const questions = draft.questions.map((question) =>
    question.key === "items" ? { ...question, key: "order_lines" } : question,
  );
  const [callback, order] = specFrom(SPEC.key, { ...draft, questions }).actions ?? [];
  assert.equal(callback?.from, "day");
  assert.equal(order?.from, "order_lines");
});

test("removing a question does not point an action at another one", () => {
  const draft = draftFrom(SPEC);
  const questions = withNewQuestion(draft.questions.filter(({ key }) => key !== "note"));
  assert.equal(new Set(questions.map(({ id }) => id)).size, questions.length);
  const spec = specFrom(SPEC.key, { ...draft, questions });
  assert.deepEqual(spec.actions, SPEC.actions);
});

test("a blank limit never becomes zero", () => {
  const draft = draftFrom(SPEC);
  const questions = draft.questions.map((question) => ({
    ...question,
    limits: { ...question.limits, min: " " },
  }));
  const score = specFrom(SPEC.key, { ...draft, questions }).fields[1];
  assert.ok(score?.type === "number" && Number.isNaN(score.min));
});

test("blank lines in a list are dropped", () => {
  const spec = specFrom(SPEC.key, { ...draftFrom(SPEC), handOverWhen: "\n One \n\nTwo\n" });
  assert.deepEqual(spec.hand_over_when, ["One", "Two"]);
});

test("only a real change counts as one", () => {
  const draft = draftFrom(SPEC);
  assert.equal(isChanged(draft, SPEC), false);
  assert.equal(isChanged({ ...draft, goal: "Something else" }, SPEC), true);
  assert.equal(isChanged({ ...draft, questions: withNewQuestion(draft.questions) }, SPEC), true);
  assert.equal(isChanged({ ...draft, goal: SPEC.goal }, SPEC), false);
});
