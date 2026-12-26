import assert from "node:assert/strict";
import { test } from "node:test";
import { InfiniteQueryObserver, QueryClient } from "@tanstack/react-query";
import {
  addExchange,
  messagesKey,
  messagesQuery,
  type Exchange,
  type NewMessage,
  type Reply,
} from "./assistant.ts";

const reply = (chat_id: string, id: string): Reply => ({
  id,
  chat_id,
  text: id,
  cards: [],
  suggestions: [],
});
const message: NewMessage = { text: "Hello" };

/** A page with this chat's one message, as the server sends it. */
const saved = (chat: string) => ({
  pageParams: [""],
  pages: [
    {
      items: [{ id: chat, text: "", file: null, reply: reply(chat, chat), created_at: "" }],
      next_before: null,
    },
  ],
});

const pause = () => new Promise((done) => setTimeout(done, 5));

function textsIn(client: QueryClient, chat: string) {
  const data = client.getQueryData<ReturnType<typeof saved>>(messagesKey(chat));
  return data?.pages.flatMap(({ items }) => items.map((item: Exchange) => item.reply.text));
}

void test("an answer is added to its own chat and to no other", () => {
  const client = new QueryClient();
  client.setQueryData(messagesKey("a"), saved("a"));
  client.setQueryData(messagesKey(""), saved("a"));
  addExchange(client, null, message, reply("b", "first in b"));
  assert.deepEqual(textsIn(client, "a"), ["a"]);
  assert.deepEqual(textsIn(client, ""), ["a"]);
  assert.deepEqual(textsIn(client, "b"), ["first in b"]);
  // The same chat, opened as the last one and by its address.
  addExchange(client, "a", message, reply("a", "next in a"));
  assert.deepEqual(textsIn(client, "a"), ["next in a", "a"]);
  assert.deepEqual(textsIn(client, ""), ["next in a", "a"]);
  assert.deepEqual(textsIn(client, "b"), ["first in b"]);
  client.clear();
});

void test("Home asks again which chat was used last each time it opens", async (context) => {
  const client = new QueryClient();
  let newest = "a";
  const answer = () => Promise.resolve(Response.json(saved(newest).pages[0]));
  const request = context.mock.method(globalThis, "fetch", answer);
  const open = async (chat: string) => {
    const observer = new InfiniteQueryObserver(client, messagesQuery(chat));
    const leave = observer.subscribe(() => undefined);
    while (observer.getCurrentResult().isPending) await pause();
    const { data } = observer.getCurrentResult();
    leave();
    await pause();
    return data?.at(-1)?.id;
  };
  assert.equal(await open(""), "a");
  newest = "b";
  assert.equal(await open(""), "b");
  assert.equal(await open("b"), "b");
  assert.equal(await open("b"), "b");
  // A chat with an address does not change under somebody who comes back to it.
  assert.equal(request.mock.callCount(), 3);
  client.clear();
});
