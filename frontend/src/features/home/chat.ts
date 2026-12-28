import { strings } from "../../strings/index.ts";
import { NEW, type Card, type Exchange, type FileKind, type Step } from "./assistant.ts";

/** A file that goes with the message. A person says what it holds: a guess would mix lists. */
export interface Attached {
  file: File;
  kind: FileKind | null;
}

interface Message {
  text: string;
  attached: Attached | null;
}

/** What the message box and the message on its way hold. The saved messages are server data. */
export interface Chat {
  /** What is typed in the box. */
  draft: string;
  attached: Attached | null;
  /** What was sent and has no answer yet. */
  sending: Message | null;
  error: Error | null;
}

export type ChatEvent =
  | { type: "typed"; text: string }
  | { type: "attached"; attached: Attached | null }
  | { type: "sent"; message: Message; isFromBox: boolean }
  | { type: "answered" }
  | { type: "failed"; error: Error };

export const NEW_CHAT: Chat = { draft: "", attached: null, sending: null, error: null };

export function chatReducer(chat: Chat, event: ChatEvent): Chat {
  switch (event.type) {
    case "typed":
      return { ...chat, draft: event.text };
    case "attached":
      return { ...chat, attached: event.attached };
    case "sent": {
      if (chat.sending !== null) return chat;
      // A ready question leaves the box as it is.
      const box = event.isFromBox ? { draft: "", attached: null } : {};
      return { ...chat, ...box, sending: event.message, error: null };
    }
    case "answered":
      return { ...chat, sending: null };
    case "failed":
      // Back into the box, before whatever was typed in the meantime.
      return {
        draft: [chat.sending?.text, chat.draft].filter(Boolean).join("\n"),
        attached: chat.attached ?? chat.sending?.attached ?? null,
        sending: null,
        error: event.error,
      };
  }
}

/** What each chat's box holds, by the chat's place: its ID, `NEW`, or "" while it is unknown. */
export type Chats = Readonly<Record<string, Chat>>;

export type ChatsEvent =
  | { type: "in"; place: string; event: ChatEvent }
  /** The place turned out to be, or became, this saved chat. Its box goes along. */
  | { type: "became"; place: string; chat: string };

export function chatsReducer(chats: Chats, change: ChatsEvent): Chats {
  if (change.type === "in") {
    const { place, event } = change;
    return { ...chats, [place]: chatReducer(chats[place] ?? NEW_CHAT, event) };
  }
  const { [change.place]: moved, ...rest } = chats;
  if (!moved) return chats;
  const old = rest[change.chat] ?? NEW_CHAT;
  const both = {
    draft: [old.draft, moved.draft].filter(Boolean).join("\n"),
    attached: moved.attached ?? old.attached,
    sending: moved.sending ?? old.sending,
    error: moved.error ?? old.error,
  };
  return { ...rest, [change.chat]: both };
}

/** One person has one message on its way at a time, whichever chat it is in. */
export function isAnswering(chats: Chats): boolean {
  return Object.values(chats).some(({ sending }) => sending !== null);
}

interface Opened {
  /** The chat in the address, `NEW`, or "" for the one used last. */
  asked: string;
  /** The chat of the loaded messages, if there are any. */
  loaded: string | null;
  /** The server has said which messages there are. */
  isKnown: boolean;
}

/** Where a message typed now belongs, and the saved chat it goes on with. Null starts a new one. */
export function placeOf({ asked, loaded, isKnown }: Opened): {
  place: string;
  chat: string | null;
} {
  if (loaded !== null) return { place: loaded, chat: loaded };
  if (asked === "") return { place: isKnown ? NEW : "", chat: null };
  // A chat that was deleted has no messages. Writing there starts a new one.
  return { place: asked, chat: isKnown || asked === NEW ? null : asked };
}

/** Ready questions, only such that have an answer. None while it is unknown whether calls exist. */
export function readyQuestions(hasCalled: boolean | undefined, isOwner: boolean): string[] {
  const { beforeCalls, ready } = strings.home.welcome;
  if (hasCalled === undefined) return [];
  if (hasCalled) return ready;
  return isOwner ? beforeCalls : beforeCalls.slice(1);
}

/** This browser reads a file itself, before the server hears of the message. */
type Work = Step | "read_file";

/** The step under way and those before it. The first one is known without asking. */
export function workSoFar(
  steps: readonly Step[],
  hasFile: boolean,
): { done: readonly Work[]; now: Work } {
  const all: Work[] = [...(hasFile ? (["read_file"] as const) : []), ...steps];
  const now = all.at(-1) ?? "understand";
  return { done: all.slice(0, -1), now };
}

const EACH_WORD = 15;
const LONGEST_ARRIVAL = 500;

/** How fast the words of a reply come in, in milliseconds. A long one must not keep people. */
export function pace(words: number): { each: number; total: number } {
  const total = Math.min(words * EACH_WORD, LONGEST_ARRIVAL);
  return { each: words > 0 ? total / words : 0, total };
}

/** A file is enough, once it is said what it holds. */
export function canSend({ draft, attached }: Pick<Chat, "draft" | "attached">): boolean {
  return attached ? attached.kind !== null : draft.trim() !== "";
}

interface Key {
  key: string;
  shiftKey: boolean;
  /** An input method, as for Hindi, is still composing: its Enter only accepts a word. */
  isComposing: boolean;
  /** 229 while composing in Safari, which ends the composition before it reports the key. */
  keyCode: number;
}

export function sendsMessage({ key, shiftKey, isComposing, keyCode }: Key): boolean {
  return key === "Enter" && !shiftKey && !isComposing && keyCode !== 229;
}

/** The newest draft of each playbook, by its reply. An older one must not offer to be saved. */
export function currentDrafts(exchanges: readonly Exchange[]): ReadonlyMap<string, string> {
  const newest = new Map<string, string>();
  for (const { reply } of exchanges) {
    for (const card of reply.cards) {
      if (card.type === "playbook_draft") newest.set(card.spec.key, reply.id);
    }
  }
  return newest;
}

/** Cards that only lead somewhere. They are one line, and nothing in them can be finished. */
const LINKS: ReadonlySet<Card["type"]> = new Set([
  "test_call",
  "stop_run",
  "invite",
  "open",
  "export",
]);

export function cardId(exchange: Pick<Exchange, "id">, index: number): string {
  return `${exchange.id} ${index}`;
}

/**
 * The one card that is large: the first unfinished one of the newest reply that has any. The
 * others are lines that can be opened.
 */
export function largeCard(
  exchanges: readonly Exchange[],
  finished: ReadonlySet<string>,
): string | null {
  const newest = exchanges.findLast(({ reply }) =>
    reply.cards.some(({ type }) => !LINKS.has(type)),
  );
  if (!newest) return null;
  const index = newest.reply.cards.findIndex(
    ({ type }, at) => !LINKS.has(type) && !finished.has(cardId(newest, at)),
  );
  return index < 0 ? null : cardId(newest, index);
}
