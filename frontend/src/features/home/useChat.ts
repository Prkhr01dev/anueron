import { useInfiniteQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { useEffect, useReducer, useRef } from "react";
import { ApiError, isWorthRetrying } from "../../api/errors.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { announce } from "../../app/announce.ts";
import { navigate, useSearchParam } from "../../app/router.tsx";
import { readFile, type ReadFile } from "../../components/fileImport/file.ts";
import { strings } from "../../strings/index.ts";
import {
  addExchange,
  chatsQuery,
  hrefOf,
  messagesQuery,
  reloadChat,
  sendMessage,
  type FileKind,
  type NewMessage,
} from "./assistant.ts";
import {
  canSend,
  chatsReducer,
  isAnswering,
  NEW_CHAT,
  placeOf,
  type Attached,
  type ChatEvent,
} from "./chat.ts";

const FILES_KEY = ["assistant", "files"] as const;

/** A file that went with a message. Only this browser tab has it, until it is reloaded. */
export interface GivenFile extends ReadFile {
  kind: FileKind;
  /** How many rows a person saved from it. */
  saved: number | null;
}

interface Outgoing {
  text: string;
  attached: Attached | null;
  /** Where it was typed. By the time of the answer, the page can show another chat. */
  place: string;
  chat: string | null;
}

/** The chat in the address, oldest message first, and the message that is being written there. */
export function useChat() {
  const client = useQueryClient();
  const [asked] = useSearchParam("chat");
  const [chats, dispatch] = useReducer(chatsReducer, {});
  /** So that trying again does not read, and count, the same file twice. */
  const lastRead = useRef<GivenFile | null>(null);
  const history = useInfiniteQuery(messagesQuery(asked));
  const { place, chat } = placeOf({
    asked,
    loaded: history.data?.at(-1)?.reply.chat_id ?? null,
    isKnown: history.isSuccess || (history.isError && !isWorthRetrying(history.error)),
  });
  // What was typed before the server said which chat is shown.
  if (place !== "" && chats[""] && chats[""].sending === null) {
    dispatch({ type: "became", place: "", chat: place });
  }
  const shown = useRef<string | null>(null);
  useEffect(() => {
    shown.current = place;
    return () => {
      shown.current = null;
    };
  }, [place]);
  const box = chats[place] ?? NEW_CHAT;
  const isBusy = isAnswering(chats);
  /** Nobody can know yet which chat a message would go to. */
  const isOpening = asked === "" && history.isPending;
  const change = (event: ChatEvent) => dispatch({ type: "in", place, event });

  async function read({ file, kind }: Attached): Promise<GivenFile | null> {
    if (kind === null) return null;
    const known = lastRead.current;
    if (known?.file === file && known.kind === kind) return known;
    const { reading } = await readFile(kind, file);
    if (reading.unread_reason) {
      const text = `${strings.files.unread} ${reading.unread_reason}`;
      throw new ApiError("unread_file", 0, text);
    }
    lastRead.current = { file, kind, reading, saved: null };
    return lastRead.current;
  }

  const request = useSubmit({
    send: async ({ text, attached, chat }: Outgoing) => {
      const given = attached && (await read(attached));
      const message: NewMessage = {
        text: text || strings.home.upload.message,
        chat,
        file: given && {
          name: given.file.name,
          kind: given.kind,
          rows: given.reading.rows.length,
          columns: given.reading.columns.map(({ name }) => name),
        },
      };
      return { message, given, reply: await sendMessage(message) };
    },
    onSuccess: ({ message, given, reply }, from) => {
      if (given) keepFile(client, reply.id, given);
      addExchange(client, from.chat, message, reply);
      void client.invalidateQueries(chatsQuery);
      dispatch({ type: "in", place: from.place, event: { type: "answered" } });
      const isHere = shown.current === from.place;
      if (from.chat === null) {
        // Its first message gave it an address of its own.
        dispatch({ type: "became", place: from.place, chat: reply.chat_id });
        if (isHere) navigate(hrefOf(reply.chat_id), { replace: true });
      }
      // Unless the person has left it meanwhile.
      if (isHere) announce(reply.text);
    },
    onError: (error, from) => {
      dispatch({ type: "in", place: from.place, event: { type: "failed", error } });
      // It may have been saved although no answer came. The list then shows it.
      if (isWorthRetrying(error)) return reloadChat(client, from.chat);
    },
  });

  function submit(text: string, attached: Attached | null, isFromBox: boolean): void {
    const message = { text: text.trim(), attached };
    if (isBusy || isOpening || !canSend({ draft: text, attached })) return;
    change({ type: "sent", message, isFromBox });
    request.submit({ ...message, place, chat });
  }

  return {
    ...box,
    id: chat,
    /** An answer is on its way in another chat, and the server takes one message at a time. */
    isBusyElsewhere: isBusy && box.sending === null,
    isOpening,
    history,
    type: (text: string) => change({ type: "typed", text }),
    attach: (attached: Attached | null) => change({ type: "attached", attached }),
    submit: () => submit(box.draft, box.attached, true),
    say: (text: string) => submit(text, null, false),
    fileOf: (id: string) => client.getQueryData<GivenFile>([...FILES_KEY, id]) ?? null,
    markSaved: (id: string, saved: number) => {
      const given = client.getQueryData<GivenFile>([...FILES_KEY, id]);
      if (given) keepFile(client, id, { ...given, saved });
    },
  };
}

export type ChatControls = ReturnType<typeof useChat>;

/** With the other data, so that signing out forgets it too. Never saved in the browser. */
function keepFile(client: QueryClient, id: string, given: GivenFile): void {
  client.setQueryDefaults(FILES_KEY, { gcTime: Infinity });
  client.setQueryData<GivenFile>([...FILES_KEY, id], given);
}
