import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../../api/client.ts";
import { href } from "../../../app/match.ts";
import { Link } from "../../../app/router.tsx";
import { Button } from "../../../components/Button.tsx";
import { Notice } from "../../../components/Notice.tsx";
import { PlainText } from "../../../components/PlainText.tsx";
import { QueryView } from "../../../components/QueryView.tsx";
import { Tag } from "../../../components/Tag.tsx";
import { formatPaise } from "../../../format.ts";
import { strings } from "../../../strings/index.ts";
import { useFreeNote } from "../../plan/queries.ts";
import { dialNote } from "../../runs/dialNote.ts";
import { LaunchDialog } from "../../runs/LaunchDialog.tsx";
import { previewQuery, RUNS_KEY } from "../../runs/queries.ts";
import type { CardOf } from "../assistant.ts";
import { CardFoot, CardFrame } from "./CardFrame.tsx";
import { useCardPlace } from "./place.ts";

const { contacts, home, runs } = strings;
const { plan } = home.cards;
const { review } = runs;
const NAMES = 12;
const NAMES_LEFT_OUT = 4;

/** Done once calls with this playbook were launched after it was suggested. */
export function CallPlanCard({ card }: { card: CardOf<"call_plan"> }) {
  const { at } = useCardPlace();
  const { data: launched } = useQuery({
    queryKey: [...RUNS_KEY, "newest"],
    queryFn: ({ signal }) => api("get", "/api/v1/runs", { query: { limit: 20 }, signal }),
    select: ({ items }) =>
      items.findLast(
        ({ playbook_id, created_at }) =>
          playbook_id === card.playbook_id && Date.parse(created_at) > Date.parse(at),
      ),
  });
  return (
    <CardFrame
      icon="run"
      title={card.title}
      done={
        launched && (
          <>
            {plan.launched}{" "}
            <Link className="text-link" href={href("/runs/:id", { id: launched.id })}>
              {plan.toPeople(launched.playbook, launched.people)}
            </Link>
          </>
        )
      }
    >
      <Plan card={card} />
    </CardFrame>
  );
}

/** Who would be called and who not, as the server works it out. Launching asks once more. */
function Plan({ card: { playbook_id, audience, message } }: { card: CardOf<"call_plan"> }) {
  const run = { playbook_id, audience, message };
  const query = useQuery(previewQuery(run));
  const freeNote = useFreeNote();
  const [launching, setLaunching] = useState<Schemas["RunPreview"] | null>(null);
  return (
    <>
      <QueryView query={query}>
        {(preview) => {
          const { eligible, excluded, highest_cost_paise, is_over_cap, can_dial, calls_are_off } =
            preview;
          return (
            <>
              <div className="tool-body">
                <p className="muted small">
                  {freeNote ?? `${plan.cost(formatPaise(highest_cost_paise))} ${review.costNote}`}
                </p>
                <div className="plan-columns">
                  <div>
                    <h4>{review.called}</h4>
                    {eligible.count === 0 ? (
                      <p>{review.nobody}</p>
                    ) : (
                      <Names people={eligible} most={NAMES} />
                    )}
                  </div>
                  <div>
                    <h4>{review.leftOut}</h4>
                    {excluded.length === 0 && <p>{plan.nobodyLeftOut}</p>}
                    {excluded.map(({ reason, ...people }) => (
                      <div key={reason} className="left-out-group">
                        <Tag
                          icon="refused"
                          text={`${review.exclusions[reason]}: ${people.count}`}
                        />
                        <Names people={people} most={NAMES_LEFT_OUT} />
                      </div>
                    ))}
                  </div>
                </div>
                <h4>{review.opening}</h4>
                <p>
                  <PlainText text={preview.spoken_opening} />
                </p>
                {is_over_cap && <Notice tone="danger">{review.overCap}</Notice>}
              </div>
              <CardFoot note={dialNote(preview) ?? plan.nothingYet}>
                {eligible.count > 0 && !is_over_cap && !calls_are_off && (
                  <Button
                    look="dark"
                    isBusy={query.isFetching}
                    onClick={() => setLaunching(preview)}
                  >
                    {can_dial
                      ? review.launch(eligible.count)
                      : review.launchBrowser(eligible.count)}
                  </Button>
                )}
              </CardFoot>
            </>
          );
        }}
      </QueryView>
      {launching && (
        <LaunchDialog
          // The dialog has a tick for this, and does not send without it.
          run={{ ...run, seen: launching.seen, is_not_advertising: true }}
          preview={launching}
          onClose={() => setLaunching(null)}
        />
      )}
    </>
  );
}

function Names({ people: { count, items }, most }: { people: Schemas["People"]; most: number }) {
  const shown = items.slice(0, most);
  return (
    <ul className="names">
      {shown.map(({ id, name, phone_last4 }) => (
        <li key={id} title={contacts.phone(phone_last4)}>
          {name ? <PlainText text={name} /> : contacts.phone(phone_last4)}
        </li>
      ))}
      {count > shown.length && <li className="faint">{plan.more(count - shown.length)}</li>}
    </ul>
  );
}
