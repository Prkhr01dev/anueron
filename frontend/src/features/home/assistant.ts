import { queryOptions } from "@tanstack/react-query";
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
