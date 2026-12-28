import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { strings } from "../../strings/index.ts";

import { CardView } from "./cards/CardView.tsx";
import { CardPlaceContext } from "./cards/place.ts";
import { cardId, currentDrafts, largeCard } from "./chat.ts";
import { Reply } from "./Reply.tsx";
import { rememberImport, savedImport } from "./savedImports.ts";
import { Thinking } from "./Thinking.tsx";
import type { ChatControls } from "./useChat.ts";

const { common, home } = strings;

interface ConversationProps {
  chat: ChatControls;
  /** Ready questions, for when the newest reply suggests nothing. */
  questions: readonly string[];
  /** Puts a suggested answer in the message box, for the person to send. */
  onSuggestion: (text: string) => void;
  /** A ready question, which is sent at once. */
  onAsk: (text: string) => void;
  /** A card's action worked, with what to say about it. */
  onDone: (text: string) => void;
}

/** Everything said so far, oldest first. What the model wrote is only ever plain text. */
export function Conversation({ chat, questions, onSuggestion, onAsk, onDone }: ConversationProps) {
  const { history, sending } = chat;
  const exchanges = history.data ?? [];
  const drafts = currentDrafts(exchanges);
  const newest = exchanges.at(-1);
  const newestPart = useScrollToNewest(newest?.id, sending !== null);
  const { finished, setFinished } = useFinished();
  const large = largeCard(exchanges, finished);
  const suggestions = newest?.reply.suggestions ?? [];
  return (
    <>
      {history.error && (
        <div className="stack">
          <ErrorNotice error={history.error} />
          <Button isBusy={history.isFetching} onClick={() => void history.refetch()}>
            {common.tryAgain}
          </Button>
        </div>
      )}
      {history.hasNextPage && (
        <div className="older">
          <Button
            look="bare"
            isBusy={history.isFetchingNextPage}
            onClick={() => void history.fetchNextPage()}
          >
            {home.older}
          </Button>
        </div>
      )}
      <ol className="messages">
        {exchanges.map((exchange) => {
          const { id, text, file, reply, created_at } = exchange;
          return (
            <li key={id}>
              <Said text={text} fileName={file?.name ?? null} />
              <Reply
                exchange={exchange}
                part={exchange === newest && sending === null ? newestPart : undefined}
              >
                {reply.cards.map((card, index) => {
                  const key = cardId(exchange, index);
                  return (
                    <Place
                      key={key}
                      id={key}
                      isLarge={key === large}
                      at={created_at}
                      onFinished={setFinished}
                    >
                      <CardView
                        card={card}
                        isReplaced={
                          card.type === "playbook_draft" && drafts.get(card.spec.key) !== reply.id
                        }
                        given={chat.fileOf(id)}
                        fileName={file?.name ?? null}
                        saved={savedImport(id)}
                        onSaved={(saved) => rememberImport(id, saved)}
                        onDone={onDone}
                      />
                    </Place>
                  );
                })}
              </Reply>
            </li>
          );
        })}
        {sending !== null && (
          <li>
            <div ref={newestPart}>
              <Said
                text={sending.text || home.upload.message}
                fileName={sending.attached?.file.name ?? null}
              />
            </div>
            <Thinking hasFile={sending.attached !== null} />
          </li>
        )}
      </ol>
      {newest && sending === null && (
        <ul
          className="ideas"
          aria-label={suggestions.length > 0 ? home.suggestions : home.questions}
        >
          {(suggestions.length > 0 ? suggestions : questions).map((text) => (
            <li key={text}>
              <Button
                size="small"
                onClick={() => (suggestions.length > 0 ? onSuggestion(text) : onAsk(text))}
              >
                {text}
              </Button>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function Said({ text, fileName }: { text: string; fileName: string | null }) {
  return (
    <div className="said">
      <h3 className="visually-hidden">{home.you}</h3>
      <p className="message-text">
        <PlainText text={text} />
      </p>
      {fileName !== null && (
        <p className="said-file">
          <Icon name="file" look="small" />
          <span className="cut">{fileName}</span>
        </p>
      )}
    </div>
  );
}

interface PlaceProps {
  id: string;
  isLarge: boolean;
  at: string;
  onFinished: (id: string, isFinished: boolean) => void;
  children: React.ReactNode;
}

function Place({ id, isLarge, at, onFinished, children }: PlaceProps) {
  const report = useCallback((isFinished: boolean) => onFinished(id, isFinished), [id, onFinished]);
  return (
    <CardPlaceContext value={{ isLarge, at, onFinished: report }}>{children}</CardPlaceContext>
  );
}

/** Each card knows from the saved records whether it is finished, and says so here. */
function useFinished() {
  const [finished, setAll] = useState<ReadonlySet<string>>(new Set());
  const setFinished = useCallback((id: string, isFinished: boolean) => {
    setAll((old) => {
      if (old.has(id) === isFinished) return old;
      const next = new Set(old);
      if (!next.delete(id)) next.add(id);
      return next;
    });
  }, []);
  return { finished, setFinished };
}

/**
 * Brings what is new to the top of the view, so that a reply is read from its start. Loading older
 * messages never scrolls.
 */
function useScrollToNewest(newestId: string | undefined, isSending: boolean) {
  const part = useRef<HTMLDivElement>(null);
  const seen = useRef<string | undefined>(undefined);
  useEffect(() => {
    const now = isSending ? "sending" : newestId;
    if (!part.current || now === seen.current) return;
    const isFirst = seen.current === undefined;
    seen.current = now;
    part.current.scrollIntoView({
      block: "start",
      behavior: isFirst || prefersStill() ? "instant" : "smooth",
    });
  }, [newestId, isSending]);
  return part;
}

function prefersStill(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}
