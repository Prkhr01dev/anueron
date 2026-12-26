import type { Card, Exchange, FileKind, Step } from "./assistant.ts";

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

const EACH_WORD = 35;
const LONGEST_ARRIVAL = 1200;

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
