import assert from "node:assert/strict";
import { test } from "node:test";
import { NEW, type Exchange } from "./assistant.ts";
import {
  canSend,
  cardId,
  chatReducer,
  chatsReducer,
  currentDrafts,
  isAnswering,
  largeCard,
  NEW_CHAT,
  pace,
  placeOf,
  readyQuestions,
  sendsMessage,
  workSoFar,
  type Attached,
  type ChatEvent,
  type Chats,
  type ChatsEvent,
} from "./chat.ts";

const after = (...events: ChatEvent[]) => events.reduce(chatReducer, NEW_CHAT);
const sent = (text: string, isFromBox = true, attached: Attached | null = null): ChatEvent => ({
  type: "sent",
  message: { text, attached },
  isFromBox,
});
const shops: Attached = { file: new File(["a"], "shops.csv"), kind: "contacts" };

void test("sending empties the box, and an answer leaves it empty", () => {
  const waiting = after(
    { type: "typed", text: "Hello" },
    { type: "attached", attached: shops },
    sent("Hello", true, shops),
  );
  assert.deepEqual(waiting, {
    ...NEW_CHAT,
    sending: { text: "Hello", attached: shops },
  });
  assert.deepEqual(chatReducer(waiting, { type: "answered" }), NEW_CHAT);
});

void test("a failure gives the text and the file back, before what was typed since", () => {
  const error = new Error("offline");
  const failed = after(
    sent("One", true, shops),
    { type: "typed", text: "Two" },
    { type: "failed", error },
  );
  assert.deepEqual(failed, { draft: "One\nTwo", attached: shops, sending: null, error });
  assert.equal(chatReducer(failed, sent("One\nTwo")).error, null);
});

void test("a file chosen since is not replaced by the one that failed", () => {
  const newer: Attached = { file: new File(["b"], "newer.csv"), kind: null };
  const events: ChatEvent[] = [sent("", true, shops), { type: "attached", attached: newer }];
  assert.equal(after(...events, { type: "failed", error: new Error("") }).attached, newer);
});

void test("a ready question keeps what is in the box", () => {
  const chat = after(
    { type: "typed", text: "Draft" },
    { type: "attached", attached: shops },
    sent("Yes", false),
  );
  assert.equal(chat.draft, "Draft");
  assert.equal(chat.attached, shops);
});

void test("one message at a time", () => {
  assert.equal(after(sent("One"), sent("Two")).sending?.text, "One");
});

void test("a file needs no words, but somebody must say what is in it", () => {
  assert.equal(canSend({ draft: " ", attached: null }), false);
  assert.equal(canSend({ draft: "Hello", attached: null }), true);
  assert.equal(canSend({ draft: "", attached: shops }), true);
  assert.equal(canSend({ draft: "Hello", attached: { ...shops, kind: null } }), false);
});

void test("the first unfinished card of the newest reply is the large one", () => {
  const exchange = (id: string, ...types: string[]) =>
    ({ id, reply: { id, cards: types.map((type) => ({ type })) } }) as unknown as Exchange;
  const older = exchange("1", "upload");
  const newer = exchange("2", "open", "upload", "call_plan");
  const all = [older, newer, exchange("3"), exchange("4", "open")];
  assert.equal(largeCard(all, new Set()), cardId(newer, 1));
  assert.equal(largeCard(all, new Set([cardId(newer, 1)])), cardId(newer, 2));
  // An older card does not open by itself because a newer one is finished.
  assert.equal(largeCard(all, new Set([cardId(newer, 1), cardId(newer, 2)])), null);
  assert.equal(largeCard([], new Set()), null);
});

void test("Enter sends, unless it makes a line or accepts a word", () => {
  const enter = { key: "Enter", shiftKey: false, isComposing: false, keyCode: 13 };
  assert.ok(sendsMessage(enter));
  assert.ok(!sendsMessage({ ...enter, shiftKey: true }));
  assert.ok(!sendsMessage({ ...enter, isComposing: true }));
  assert.ok(!sendsMessage({ ...enter, keyCode: 229 }));
  assert.ok(!sendsMessage({ ...enter, key: "a" }));
});

void test("only the newest draft of a playbook is current", () => {
  const draft = (id: string, key: string) =>
    ({
      id,
      reply: { id, cards: [{ type: "playbook_draft", spec: { key } }, { type: "open" }] },
    }) as unknown as Exchange;
  const newest = currentDrafts([draft("1", "a"), draft("2", "b"), draft("3", "a")]);
  assert.deepEqual(
    [...newest],
    [
      ["a", "3"],
      ["b", "2"],
    ],
  );
});

void test("the last step is under way, and a file is read before the server hears of it", () => {
  assert.deepEqual(workSoFar([], false), { done: [], now: "understand" });
  assert.deepEqual(workSoFar([], true), { done: [], now: "read_file" });
  assert.deepEqual(workSoFar(["understand", "look_up"], true), {
    done: ["read_file", "understand"],
    now: "look_up",
  });
});

void test("a short reply comes in word by word, and a long one takes no longer than a moment", () => {
  assert.deepEqual(pace(0), { each: 0, total: 0 });
  assert.deepEqual(pace(10), { each: 15, total: 150 });
  assert.deepEqual(pace(400), { each: 1.25, total: 500 });
});

const inChats = (...changes: ChatsEvent[]) => changes.reduce<Chats>(chatsReducer, {});
const at = (place: string, event: ChatEvent): ChatsEvent => ({ type: "in", place, event });

void test("a message on its way shows only in the chat it was typed in", () => {
  const chats = inChats(at(NEW, sent("For B")));
  assert.equal(chats[NEW]?.sending?.text, "For B");
  assert.equal(chats.a, undefined);
  // The server takes one at a time, so no other chat may send meanwhile.
  assert.ok(isAnswering(chats));
  const answered = [at(NEW, { type: "answered" }), { type: "became", place: NEW, chat: "b" }];
  const later = (answered as ChatsEvent[]).reduce(chatsReducer, chats);
  assert.ok(!isAnswering(later));
  assert.deepEqual(later, { b: NEW_CHAT });
});

void test("a failure comes back to the chat it was typed in", () => {
  const error = new Error("offline");
  const chats = inChats(
    at("a", sent("One")),
    at("b", { type: "typed", text: "Two" }),
    at("a", { type: "failed", error }),
  );
  assert.equal(chats.a?.draft, "One");
  assert.deepEqual(chats.b, { ...NEW_CHAT, draft: "Two" });
});

void test("each chat keeps its own unsent text", () => {
  const chats = inChats(at("a", { type: "typed", text: "unsent draft" }));
  assert.equal(chats.a?.draft, "unsent draft");
  assert.equal(chats[NEW], undefined);
});

void test("text typed before the chat was known joins the one that was opened", () => {
  const chats = inChats(
    at("a", { type: "typed", text: "Old" }),
    at("", { type: "typed", text: "New" }),
    { type: "became", place: "", chat: "a" },
  );
  assert.deepEqual(chats, { a: { ...NEW_CHAT, draft: "Old\nNew" } });
});

void test("a message belongs to the chat in the address, also while that is loading", () => {
  const loading = { loaded: null, isKnown: false };
  assert.deepEqual(placeOf({ asked: "a", ...loading }), { place: "a", chat: "a" });
  assert.deepEqual(placeOf({ asked: "", ...loading }), { place: "", chat: null });
  assert.deepEqual(placeOf({ asked: NEW, ...loading }), { place: NEW, chat: null });
  const last = { asked: "", loaded: "a", isKnown: true };
  assert.deepEqual(placeOf(last), { place: "a", chat: "a" });
  const empty = { loaded: null, isKnown: true };
  assert.deepEqual(placeOf({ asked: "", ...empty }), { place: NEW, chat: null });
  assert.deepEqual(placeOf({ asked: "gone", ...empty }), { place: "gone", chat: null });
});

void test("before the first call no question is offered that has no answer yet", () => {
  assert.equal(readyQuestions(undefined, true).length, 0);
  assert.equal(readyQuestions(false, true).length, 2);
  assert.deepEqual(readyQuestions(false, false), ["What can you do for me?"]);
  assert.equal(readyQuestions(true, false).length, 3);
});
