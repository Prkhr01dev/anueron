import type { UseQueryResult } from "@tanstack/react-query";
import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { Bones } from "../../components/Bones.tsx";
import { Button } from "../../components/Button.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { formatPosition } from "../../format.ts";
import { strings } from "../../strings/index.ts";

const text = strings.approvals.exchange;
const { speakers } = strings.calls;

interface ExchangeProps {
  /** Loaded after the request, which can be decided without it. */
  call: UseQueryResult<Schemas["CallDetail"]>;
  quotes: readonly Schemas["Quote"][];
}

/** What was said just before and after the quote, or all of it. */
export function Exchange({ call, quotes }: ExchangeProps) {
  return (
    <QueryView query={call} loading={<Bones lines={4} />}>
      {({ transcript }) =>
        transcript.length === 0 ? (
          <p className="muted">{text.empty}</p>
        ) : (
          <Talk lines={transcript} quotes={quotes} />
        )
      }
    </QueryView>
  );
}

interface TalkProps {
  lines: readonly Schemas["TranscriptLine"][];
  quotes: readonly Schemas["Quote"][];
}

function Talk({ lines, quotes }: TalkProps) {
  const [isWhole, setIsWhole] = useState(false);
  const quoted = new Set(quotes.map(({ utterance_id }) => utterance_id));
  const first = lines.findIndex(({ id }) => quoted.has(id));
  const last = lines.findLastIndex(({ id }) => quoted.has(id));
  // One line before, and two after: the answer, and what the agent made of it.
  const around = first < 0 ? lines.slice(0, 4) : lines.slice(Math.max(0, first - 1), last + 3);
  const shown = isWhole ? lines : around;
  return (
    <section aria-labelledby="exchange-title">
      <div className="split">
        <h3 id="exchange-title">{isWhole || first < 0 ? text.whole : text.around}</h3>
        {around.length < lines.length && (
          <Button
            look="bare"
            size="small"
            aria-expanded={isWhole}
            onClick={() => setIsWhole(!isWhole)}
          >
            {isWhole ? text.showLess : text.showWhole(lines.length)}
          </Button>
        )}
      </div>
      <ol className="exchange">
        {shown.map(({ id, speaker, text: words, start_ms }) => (
          <li key={id} className={quoted.has(id) ? `${speaker} quoted` : speaker}>
            <span className="at">{formatPosition(start_ms)}</span>
            <span className="by">{speakers[speaker]}</span>
            <p>
              <PlainText text={words} />
            </p>
          </li>
        ))}
      </ol>
    </section>
  );
}
