import {
  useInfiniteQuery,
  useQueryClient,
  type InfiniteData,
  type QueryClient,
} from "@tanstack/react-query";
import { useEffect, useReducer, useRef } from "react";
import { ApiError, isWorthRetrying } from "../../api/errors.ts";
import type { PageOf } from "../../api/usePages.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { announce } from "../../app/announce.ts";
import { navigate, useSearchParam } from "../../app/router.tsx";
import { readFile, type ReadFile } from "../../components/fileImport/file.ts";
import { strings } from "../../strings/index.ts";
import {
  chatsQuery,
  hrefOf,
  messagesKey,
  readMessages,
  sendMessage,
  type Exchange,
  type FileKind,
  type NewMessage,
  type Reply,
} from "./assistant.ts";
import { canSend, chatReducer, NEW_CHAT, type Attached } from "./chat.ts";

const FILES_KEY = ["assistant", "files"] as const;

/** A file that went with a message. Only this browser tab has it, until it is reloaded. */
export interface GivenFile extends ReadFile {
  kind: FileKind;
  /** How many rows a person saved from it. */
  saved: number | null;
}

/** One chat, oldest message first, and the message that is being written. */
export function useChat() {
  const client = useQueryClient();
  const [asked] = useSearchParam("chat");
  const key = messagesKey(asked);
  const [chat, dispatch] = useReducer(chatReducer, NEW_CHAT);
  /** So that trying again does not read, and count, the same file twice. */
  const lastRead = useRef<GivenFile | null>(null);
  const isMounted = useRef(false);
  useEffect(() => {
    isMounted.current = true;
    return () => {
      isMounted.current = false;
    };
  }, []);
  const history = useInfiniteQuery({
    queryKey: key,
    queryFn: ({ pageParam, signal }) => readMessages(asked, pageParam, signal),
    initialPageParam: "",
    getNextPageParam: (page) => page.next_before,
    select: ({ pages }) => pages.flatMap((page) => page.items).toReversed(),
    // Only this page adds to it, so nothing changes under somebody who is reading.
    staleTime: Infinity,
  });
  const chatId = history.data?.at(-1)?.reply.chat_id ?? null;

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
    send: async ({ text, attached }: { text: string; attached: Attached | null }) => {
      const given = attached && (await read(attached));
      const message: NewMessage = {
        text: text || strings.home.upload.message,
        chat: chatId,
        file: given && {
          name: given.file.name,
          kind: given.kind,
          rows: given.reading.rows.length,
          columns: given.reading.columns.map(({ name }) => name),
        },
      };
      return { message, given, reply: await sendMessage(message) };
    },
    onSuccess: ({ message, given, reply }) => {
      if (given) keepFile(client, reply.id, given);
      if (chatId === null) {
        // Its first message gave it an address of its own.
        addExchange(client, messagesKey(reply.chat_id), message, reply);
        // Unless the person has left it meanwhile.
        const shown = new URLSearchParams(location.search).get("chat") ?? "";
        const isHere = isMounted.current && shown === asked;
        if (isHere) navigate(hrefOf(reply.chat_id), { replace: true });
      } else addExchange(client, key, message, reply);
      void client.invalidateQueries(chatsQuery);
      dispatch({ type: "answered" });
      announce(reply.text);
    },
    onError: (error) => {
      dispatch({ type: "failed", error });
      // It may have been saved although no answer came. The list then shows it.
      if (isWorthRetrying(error)) {
        void client.invalidateQueries(chatsQuery);
        return client.invalidateQueries({ queryKey: key });
      }
    },
  });

  function submit(text: string, attached: Attached | null, isFromBox: boolean): void {
    const message = { text: text.trim(), attached };
    if (chat.sending !== null || !canSend({ draft: text, attached })) return;
    dispatch({ type: "sent", message, isFromBox });
    request.submit(message);
  }

  return {
    ...chat,
    id: chatId,
    history,
    type: (text: string) => dispatch({ type: "typed", text }),
    attach: (attached: Attached | null) => dispatch({ type: "attached", attached }),
    submit: () => submit(chat.draft, chat.attached, true),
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

function addExchange(
  client: QueryClient,
  key: ReturnType<typeof messagesKey>,
  { text, file }: NewMessage,
  reply: Reply,
): void {
  client.setQueryData<InfiniteData<PageOf<Exchange>, string>>(key, (saved) => {
    const created_at = new Date().toISOString();
    const exchange: Exchange = { id: reply.id, text, file: file ?? null, reply, created_at };
    const [newest, ...older] = saved?.pages ?? [];
    return {
      pageParams: saved?.pageParams ?? [""],
      pages: [
        { items: [exchange, ...(newest?.items ?? [])], next_before: newest?.next_before ?? null },
        ...older,
      ],
    };
  });
}
