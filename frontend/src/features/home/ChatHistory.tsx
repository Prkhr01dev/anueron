import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { announce } from "../../app/announce.ts";
import { Link } from "../../app/router.tsx";
import { Bones } from "../../components/Bones.tsx";
import { Button } from "../../components/Button.tsx";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { Drawer } from "../../components/Drawer.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { formatDayTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { chatsQuery, deleteChat, hrefOf, messagesKey, NEW, type Chat } from "./assistant.ts";

const { home } = strings;

interface ChatHistoryProps {
  /** The chat on the page. */
  current: string | null;
  onClose: () => void;
  /** The chat on the page was deleted. */
  onCurrentDeleted: () => void;
}

/** The server lists no more: `MOST_CHATS` in `backend/app/assistant/service.py`. */
const MOST_CHATS = 100;

/** The person's own chats. Each opens where it ended, and can be continued. */
export function ChatHistory({ current, onClose, onCurrentDeleted }: ChatHistoryProps) {
  const client = useQueryClient();
  const query = useQuery(chatsQuery);
  const [deleting, setDeleting] = useState<Chat | null>(null);
  return (
    <Drawer title={home.history.title} onClose={onClose}>
      <QueryView query={query} loading={<Bones lines={6} />}>
        {(chats) =>
          chats.length === 0 ? (
            <p className="muted">{home.history.none}</p>
          ) : (
            <>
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
                      onClick={() => setDeleting(chat)}
                    >
                      {home.history.delete}
                    </Button>
                  </li>
                ))}
              </ul>
              {chats.length >= MOST_CHATS && (
                <p className="muted small">{home.history.newest(MOST_CHATS)}</p>
              )}
            </>
          )
        }
      </QueryView>
      {deleting && (
        <ConfirmDialog
          title={home.history.deleteTitle}
          text={home.history.deleteText}
          confirm={home.history.delete}
          send={() => deleteChat(deleting.id)}
          onSuccess={async () => {
            announce(home.history.deleted);
            setDeleting(null);
            client.removeQueries({ queryKey: messagesKey(deleting.id) });
            client.removeQueries({ queryKey: messagesKey("") });
            await client.invalidateQueries(chatsQuery);
            if (deleting.id === current) onCurrentDeleted();
          }}
          onClose={() => setDeleting(null)}
        />
      )}
    </Drawer>
  );
}

export const NEW_CHAT_HREF = hrefOf(NEW);
