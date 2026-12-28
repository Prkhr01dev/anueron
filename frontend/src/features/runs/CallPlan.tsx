import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { problemsOf } from "../../api/errors.ts";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { InPages } from "../../components/InPages.tsx";
import { Notice } from "../../components/Notice.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { cn } from "../../components/ui/cn.ts";
import { Collapsible } from "../../components/ui/Collapsible.tsx";
import { Meter } from "../../components/ui/Meter.tsx";
import { formatPaise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { describe } from "../contacts/describe.ts";
import { useFreeNote } from "../plan/queries.ts";
import { dialNote } from "./dialNote.ts";
import { LaunchDialog } from "./LaunchDialog.tsx";
import type { CallPlanState } from "./useCallPlan.ts";

type People = Schemas["People"];

const { review } = strings.runs;

interface CallPlanProps {
  state: CallPlanState;
  /** What the opening is spoken in. */
  language: Schemas["Language"] | undefined;
}

/**
 * Who would be called, who is left out and why, and the highest cost, as the server works it out.
 * Launching needs a person: it opens a dialog that sends exactly what was on the screen.
 */
export function CallPlan({ state: { plan, query, isCurrent }, language }: CallPlanProps) {
  const [launching, setLaunching] = useState<Schemas["NewRun"] | null>(null);
  const [launched, setLaunched] = useState<Schemas["RunPreview"] | null>(null);
  // It stands beside the message, where it can be put right.
  if (problemsOf(query.error).has("message")) return <Notice>{review.fixMessage}</Notice>;
  return (
    <QueryView query={query}>
      {(preview) => (
        <div
          className={cn("grid gap-4 transition-opacity duration-150", !isCurrent && "opacity-60")}
          aria-busy={!isCurrent}
        >
          <Numbers preview={preview} />
          {preview.eligible.count === 0 ? (
            <Notice>{review.nobody}</Notice>
          ) : (
            !preview.is_over_cap &&
            !preview.calls_are_off && (
              <Button
                look="dark"
                isBusy={!isCurrent}
                onClick={() => {
                  setLaunching({ ...plan, seen: preview.seen, is_not_advertising: true });
                  setLaunched(preview);
                }}
              >
                {preview.can_dial
                  ? review.launch(preview.eligible.count)
                  : review.launchBrowser(preview.eligible.count)}
              </Button>
            )
          )}
          <Details preview={preview} language={language} />
          {launching && launched && (
            <LaunchDialog run={launching} preview={launched} onClose={() => setLaunching(null)} />
          )}
        </div>
      )}
    </QueryView>
  );
}

/** How many, and the most it can cost. What stands in the way comes right below. */
function Numbers({ preview }: { preview: Schemas["RunPreview"] }) {
  const { eligible, highest_cost_paise, is_over_cap } = preview;
  const all = eligible.count + leftOutOf(preview);
  const note = dialNote(preview);
  const freeNote = useFreeNote();
  return (
    <>
      <div className="grid gap-2">
        <p className="flex items-baseline gap-2">
          <span className="font-heading text-4xl leading-none">{eligible.count}</span>
          <span className="font-medium">{review.willBeCalled}</span>
        </p>
        {all > 0 && (
          <>
            <Meter
              label={review.called}
              value={eligible.count}
              max={all}
              text={review.ofAll(eligible.count, all)}
            />
            <p className="text-sm text-muted-foreground">{review.ofAll(eligible.count, all)}</p>
          </>
        )}
      </div>
      {freeNote ? (
        <Notice>{freeNote}</Notice>
      ) : (
        <div className="flex items-baseline justify-between gap-4 border-t pt-3">
          <span>
            <span className="block font-medium">{review.cost}</span>
            <span className="text-sm text-muted-foreground">{review.costNote}</span>
          </span>
          <span className="font-heading text-2xl">{formatPaise(highest_cost_paise)}</span>
        </div>
      )}
      {is_over_cap && <Notice tone="danger">{review.overCap}</Notice>}
      {note && <Notice>{note}</Notice>}
    </>
  );
}

function leftOutOf({ excluded }: Schemas["RunPreview"]): number {
  return excluded.reduce((sum, { count }) => sum + count, 0);
}

function Details({
  preview,
  language,
}: Pick<CallPlanProps, "language"> & {
  preview: Schemas["RunPreview"];
}) {
  const { eligible, excluded, spoken_opening } = preview;
  return (
    <>
      <div className="grid gap-2 border-t pt-3">
        <h3 className="font-medium">{review.opening}</h3>
        <blockquote
          lang={language}
          className="rounded-xl bg-night px-4 py-3.5 text-[0.9375rem] leading-relaxed wrap-anywhere text-white"
        >
          {spoken_opening}
        </blockquote>
      </div>
      <div className="divide-y border-t">
        <PeopleList title={review.called} {...eligible} />
        {excluded.map(({ reason, ...people }) => (
          <PeopleList key={reason} title={review.exclusions[reason]} isLeftOut {...people} />
        ))}
      </div>
    </>
  );
}

interface PeopleListProps extends People {
  title: string;
  isLeftOut?: boolean;
}

function PeopleList({ title, isLeftOut = false, count, items }: PeopleListProps) {
  if (count === 0) return null;
  return (
    <Collapsible
      title={
        <>
          <span className={isLeftOut ? "text-faint" : "text-success-foreground"}>
            <Icon name={isLeftOut ? "refused" : "verified"} look="small" />
          </span>
          {title}
          <span className="text-muted-foreground">{count}</span>
        </>
      }
    >
      <div className="max-h-80 overflow-y-auto pb-3">
        <InPages label={title} rows={items}>
          {(shown) => (
            <ul className="grid gap-1.5 pl-6">
              {shown.map((person) => (
                <li key={person.id} className="wrap-anywhere">
                  <PlainText text={describe(person)} />
                </li>
              ))}
            </ul>
          )}
        </InPages>
        {items.length < count && (
          <p className="text-sm text-muted-foreground">{review.first(items.length, count)}</p>
        )}
      </div>
    </Collapsible>
  );
}
