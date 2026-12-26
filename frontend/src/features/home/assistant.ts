import {
  infiniteQueryOptions,
  queryOptions,
  type InfiniteData,
  type QueryClient,
} from "@tanstack/react-query";
import { api, type Schemas } from "../../api/client.ts";
import type { PageOf } from "../../api/usePages.ts";

export type FileKind = Schemas["FileKind"];
export type Filters = Schemas["Filters"];
/** One message and its reply. */
export type Exchange = Schemas["AssistantExchange"];
export type Reply = Schemas["AssistantReply"];
export type NewMessage = Schemas["NewMessage"];
export type Chat = Schemas["Chat"];
/** A suggestion. Its button opens the normal way to do it, and the server checks that again. */
export type Card = Reply["cards"][number];
export type CardOf<Type extends Card["type"]> = Extract<Card, { type: Type }>;

const PATH = "/api/v1/assistant/messages";

const ASSISTANT_KEY = ["assistant"] as const;

/** In the address, for a chat that has no message yet. "" is the chat used last. */
export const NEW = "new";

export function messagesKey(chat: string) {
  return [...ASSISTANT_KEY, "messages", chat] as const;
}

export function hrefOf(chat: string): string {
  return `/home?chat=${chat}`;
}

export const chatsQuery = queryOptions({
  queryKey: [...ASSISTANT_KEY, "chats"],
  queryFn: ({ signal }) => api("get", "/api/v1/assistant/chats", { signal }),
});

export type Step = Schemas["Step"];

/** Asked for again and again while a message waits for its answer. */
export const progressQuery = queryOptions({
  queryKey: [...ASSISTANT_KEY, "progress"],
  queryFn: ({ signal }) => api("get", "/api/v1/assistant/progress", { signal }),
  refetchInterval: 700,
  retry: false,
  staleTime: 0,
  // The steps of the last message say nothing about the next one.
  gcTime: 0,
});

/** The newest first. */
export function readMessages(
  chat: string,
  before: string,
  signal: AbortSignal,
): Promise<PageOf<Exchange>> {
  if (chat === NEW) return Promise.resolve({ items: [], next_before: null });
  const query = { ...(chat && { chat }), ...(before && { before }) };
  return api("get", PATH, { query, signal });
}

export function sendMessage(message: NewMessage): Promise<Reply> {
  return api("post", PATH, { body: message });
}

export function deleteChat(id: string): Promise<unknown> {
  return api("delete", "/api/v1/assistant/chats/{chat_id}", { path: { chat_id: id } });
}

/** The messages of one chat, oldest first. "" is the chat used last. */
export function messagesQuery(chat: string) {
  return infiniteQueryOptions({
    queryKey: messagesKey(chat),
    queryFn: ({ pageParam, signal }) => readMessages(chat, pageParam, signal),
    initialPageParam: "",
    getNextPageParam: (page) => page.next_before,
    select: ({ pages }) => pages.flatMap((page) => page.items).toReversed(),
    // Only this page adds to it, so nothing changes under somebody who is reading.
    staleTime: Infinity,
    // Which chat was used last can be another one each time Home opens.
    ...(chat === "" && { gcTime: 0 }),
  });
}

type Saved = InfiniteData<PageOf<Exchange>, string>;

/** Adds an answered message to its own chat, wherever that is loaded, and to no other. */
export function addExchange(
  client: QueryClient,
  started: string | null,
  { text, file }: NewMessage,
  reply: Reply,
): void {
  const created_at = new Date().toISOString();
  const exchange: Exchange = { id: reply.id, text, file: file ?? null, reply, created_at };
  if (started === null) {
    client.setQueryData<Saved>(messagesKey(reply.chat_id), {
      pageParams: [""],
      pages: [{ items: [exchange], next_before: null }],
    });
    return;
  }
  for (const key of keysOf(client, started)) {
    const saved = client.getQueryData<Saved>(key);
    const [newest, ...older] = saved?.pages ?? [];
    if (!saved || !newest) {
      // Still loading, perhaps without this message.
      void client.invalidateQueries({ queryKey: key });
      continue;
    }
    const first = { ...newest, items: [exchange, ...newest.items] };
    client.setQueryData<Saved>(key, { ...saved, pages: [first, ...older] });
  }
}

/** Loads a chat again, because a message may have been saved in it. Null is none so far. */
export async function reloadChat(client: QueryClient, chat: string | null): Promise<void> {
  const keys = [chatsQuery.queryKey, ...keysOf(client, chat)];
  await Promise.all(keys.map((queryKey) => client.invalidateQueries({ queryKey })));
}

/** A chat can be loaded by its own address and as the one used last. */
function keysOf(client: QueryClient, chat: string | null) {
  const last = client.getQueryData<Saved>(messagesKey(""));
  const isLast = last && (last.pages[0]?.items[0]?.reply.chat_id ?? null) === chat;
  return [...(chat === null ? [] : [messagesKey(chat)]), ...(isLast ? [messagesKey("")] : [])];
}
