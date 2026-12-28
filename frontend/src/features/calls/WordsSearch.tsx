import { queryOptions, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { Bones } from "../../components/Bones.tsx";
import { Button } from "../../components/Button.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { Icon } from "../../components/Icon.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { formatDayTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { linkTo } from "../evidence/links.ts";

const { calls } = strings;
const { words } = calls;
/** As in `app/core/search.py`. */
const LONGEST_SEARCH = 100;

/** Each search is paid for, so it is sent once and never again by itself. */
function wordsQuery(q: string) {
  return queryOptions({
    queryKey: ["quotes", q],
    queryFn: ({ signal }) => api("get", "/api/v1/quotes", { query: { q }, signal }),
    enabled: q !== "",
    staleTime: Infinity,
    retry: false,
  });
}

/** Finds what people said, by its meaning. The words never go into the address. */
export function WordsSearch() {
  const [text, setText] = useState("");
  const [asked, setAsked] = useState("");
  const query = useQuery(wordsQuery(asked));
  return (
    <div className="stack">
      <form
        className="words-search"
        role="search"
        onSubmit={(event) => {
          event.preventDefault();
          setAsked(text.trim());
        }}
      >
        <label className="search">
          <span className="visually-hidden">{words.label}</span>
          <Icon name="search" />
          <input
            type="search"
            value={text}
            placeholder={words.placeholder}
            maxLength={LONGEST_SEARCH}
            autoComplete="off"
            enterKeyHint="search"
            required
            onChange={({ target }) => setText(target.value)}
          />
        </label>
        <Button type="submit" isBusy={query.isFetching}>
          {words.search}
        </Button>
      </form>
      {asked === "" ? (
        <p className="muted small">{words.hint}</p>
      ) : (
        <div className="words-found" aria-live="polite" aria-busy={query.isFetching}>
          <QueryView query={query} loading={<Bones lines={4} />}>
            {({ items }) =>
              items.length === 0 ? (
                <EmptyState icon="search" text={words.none} />
              ) : (
                <>
                  <p className="muted small">{words.note}</p>
                  <ul className="panel words-list">
                    {items.map((found) => (
                      <Found key={found.lines[0]?.utterance_id ?? found.call_id} {...found} />
                    ))}
                  </ul>
                </>
              )
            }
          </QueryView>
        </div>
      )}
    </div>
  );
}

function Found({ call_id, playbook, started_at, lines }: Schemas["FoundQuote"]) {
  // The caller's own words are what somebody looks for. The agent's line only leads to them.
  const line = lines.find(({ speaker }) => speaker === "contact") ?? lines[0];
  return (
    <li>
      <div>
        {lines.map(({ utterance_id, speaker, text }) => (
          <p key={utterance_id} className={speaker === "agent" ? "muted" : undefined}>
            <span className="faint small">{calls.speakers[speaker]}: </span>“
            <PlainText text={text} />”
          </p>
        ))}
        <p className="faint small">
          {[playbook, started_at && formatDayTime(started_at)].filter(Boolean).join(", ")}
        </p>
      </div>
      {line && (
        <Link className="text-link" href={linkTo(call_id, line)}>
          {words.open}
        </Link>
      )}
    </li>
  );
}
