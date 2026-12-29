import assert from "node:assert/strict";
import { test } from "node:test";
import { addressOf, freeNoteOf, mailtoFor, planStateOf } from "./state.ts";

const FREE = { kind: "free", call_minutes: 2, free_calls_left: 3 } as const;
const FULL = { kind: "full", call_minutes: 3, free_calls_left: null } as const;
const failure = new Error("no answer");

test("what the account has comes from the server's answer", () => {
  assert.equal(planStateOf({ data: FREE, error: null }), "unused");
  assert.equal(planStateOf({ data: { ...FREE, free_calls_left: 0 }, error: null }), "used");
  assert.equal(planStateOf({ data: FULL, error: null }), "full");
});

test("without an answer the free calls never look used", () => {
  assert.equal(planStateOf({ data: undefined, error: null }), "loading");
  assert.equal(planStateOf({ data: undefined, error: failure }), "failed");
  assert.equal(planStateOf({ data: FREE, error: failure }), "unused");
});

test("only a free account is told about its free calls where a cost would stand", () => {
  assert.equal(freeNoteOf(undefined), null);
  assert.equal(freeNoteOf(FULL), null);
  assert.match(freeNoteOf(FREE) ?? "", /^3 free calls left, up to 2 minutes each\./);
  assert.match(
    freeNoteOf({ ...FREE, free_calls_left: 1 }) ?? "",
    /^1 free call left, up to 2 minutes\./,
  );
  assert.match(freeNoteOf({ ...FREE, free_calls_left: 0 }) ?? "", /are used/);
});

test("a slow address is not a missing one", () => {
  assert.equal(addressOf({ data: undefined, error: null }), undefined);
  assert.equal(addressOf({ data: undefined, error: failure }), null);
  assert.equal(addressOf({ data: { email: null }, error: null }), null);
  assert.equal(
    addressOf({ data: { email: "hello@example.test" }, error: null }),
    "hello@example.test",
  );
});

test("the message starts with a subject and nothing else", () => {
  assert.equal(
    mailtoFor("hello@example.test"),
    "mailto:hello@example.test?subject=Anueron%20plans",
  );
});
