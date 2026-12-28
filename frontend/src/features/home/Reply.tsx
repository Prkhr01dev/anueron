import { useState, type CSSProperties, type ReactNode, type Ref } from "react";
import { PlainText } from "../../components/PlainText.tsx";
import { strings } from "../../strings/index.ts";
import type { Exchange } from "./assistant.ts";
import { pace } from "./chat.ts";

/** A reply this young has just arrived. An older one was only opened again. */
const NEW_FOR = 1500;

interface ReplyProps {
  exchange: Exchange;
  part: Ref<HTMLDivElement> | undefined;
  /** Its cards, which follow once the words are there. */
  children: ReactNode;
}

/** A new reply comes in word by word, in half a second. Its text is whole from the start. */
export function Reply({ exchange, part, children }: ReplyProps) {
  const { reply, created_at } = exchange;
  const [isNew] = useState(() => Date.now() - Date.parse(created_at) < NEW_FOR);
  const words = reply.text.split(/(?<=\s)(?=\S)/u);
  const { each, total } = pace(words.length);
  return (
    <div
      className={isNew ? "reply arriving" : "reply"}
      // eslint-disable-next-line no-restricted-syntax -- React sets this by script, which the CSP allows
      style={isNew ? ({ "--each": `${each}ms`, "--total": `${total}ms` } as CSSProperties) : {}}
      ref={part}
    >
      <h3 className="visually-hidden">{strings.home.assistant}</h3>
      <p className="message-text">
        {isNew ? (
          words.map((word, index) => (
            // eslint-disable-next-line no-restricted-syntax -- React sets this by script, which the CSP allows
            <span key={index} className="word" style={{ "--at": index } as CSSProperties}>
              <PlainText text={word} />
            </span>
          ))
        ) : (
          <PlainText text={reply.text} />
        )}
      </p>
      {children}
    </div>
  );
}
