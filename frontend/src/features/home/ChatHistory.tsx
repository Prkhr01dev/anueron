import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { afterDrawing } from "../../app/announce.ts";
import { Link } from "../../app/router.tsx";
import { Bones } from "../../components/Bones.tsx";
import { Button } from "../../components/Button.tsx";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { Drawer } from "../../components/Drawer.tsx";
import { Paged } from "../../components/Paged.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { SavedNote } from "../../components/SavedNote.tsx";
import { toast } from "../../components/toast.ts";
import { formatDayTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { CHATS_KEY, deleteChat, hrefOf, messagesKey, NEW, type Chat } from "./assistant.ts";

const { home } = strings;

interface ChatHistoryProps {
  /** The chat on the page. */
  current: string | null;
  onClose: () => void;
  /** The chat on the page was deleted. */
  onCurrentDeleted: () => void;
}

/** The person's own chats. Each opens where it ended, and can be continued. */
export function ChatHistory({ current, onClose, onCurrentDeleted }: ChatHistoryProps) {
  const client = useQueryClient();
  const query = usePages({
    queryKey: CHATS_KEY,
    load: (query, signal) => api("get", "/api/v1/assistant/chats", { query, signal }),
  });
  const [deleting, setDeleting] = useState<Chat | null>(null);
  const [result, setResult] = useState("");
  return (
    <Drawer title={home.history.title} onClose={onClose}>
      <SavedNote text={result} />
      <QueryView query={query} loading={<Bones lines={6} />}>
        {(chats) =>
          chats.length === 0 ? (
            <p className="muted">{home.history.none}</p>
          ) : (
            <Paged label={home.history.title} pages={query}>
              <ul className="chat-list">
                {chats.map((chat) => (
                  <li key={chat.id}>
                    <Link
                      className="chat-link"
                      href={hrefOf(chat.id)}
                      aria-current={chat.id === current ? "true" : undefined}
                      onClick={onClose}
                    >
                      <PlainText text={chat.title} />
                      <span className="muted small">{formatDayTime(chat.last_at)}</span>
                    </Link>
                    <Button
                      look="bare"
                      size="small"
                      aria-label={home.history.deleteOne(chat.title)}
                      onClick={() => {
                        setResult("");
                        setDeleting(chat);
                      }}
                    >
                      {home.history.delete}
                    </Button>
                  </li>
                ))}
              </ul>
            </Paged>
          )
        }
      </QueryView>
      {deleting && (
        <ConfirmDialog
          title={home.history.deleteTitle}
          text={home.history.deleteText}
          confirm={home.history.delete}
          isDestructive
          send={() => deleteChat(deleting.id)}
          onSuccess={async () => {
            setDeleting(null);
            client.removeQueries({ queryKey: messagesKey(deleting.id) });
            client.removeQueries({ queryKey: messagesKey("") });
            await client.invalidateQueries({ queryKey: CHATS_KEY });
            if (deleting.id === current) {
              onCurrentDeleted();
              toast(home.history.deleted);
            } else {
              afterDrawing(() => setResult(home.history.deleted));
            }
          }}
          onClose={() => setDeleting(null)}
        />
      )}
    </Drawer>
  );
}

export const NEW_CHAT_HREF = hrefOf(NEW);
