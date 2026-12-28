import { useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { api, urlOf, type Schemas } from "../../api/client.ts";
import { afterDrawing } from "../../app/announce.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Bones } from "../../components/Bones.tsx";
import { Button } from "../../components/Button.tsx";
import { Drawer } from "../../components/Drawer.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { SavedNote } from "../../components/SavedNote.tsx";
import { formatDayTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { timeOf } from "../calls/callState.ts";
import { CallStateTag } from "../calls/CallStateTag.tsx";
import { CALLS_KEY } from "../calls/queries.ts";
import { PlayButton } from "../evidence/ClipButton.tsx";
import { useOptOutClip } from "../evidence/useClip.ts";
import { itemsOf } from "../orders/items.ts";
import { ORDERS_KEY } from "../orders/queries.ts";
import { StageTag } from "../orders/tags.tsx";
import { callPeople } from "../runs/handOver.ts";
import { Consent } from "./Consent.tsx";
import { mayBeCalled } from "./agreed.ts";
import { nameOf } from "./describe.ts";
import { contactQuery, optOutsQuery } from "./queries.ts";
import { StopContacting } from "./StopContacting.tsx";

type Contact = Schemas["ContactSummary"];

const { contacts, errors } = strings;
const SHOWN = 5;
const PURPOSES = ["ai_call", "whatsapp"] as const;

interface ContactPanelProps {
  id: string;
  onStopped: () => void;
  onClose: () => void;
}

/** One person: what they agreed to, and what happened with them lately. */
export function ContactPanel({ id, onStopped, onClose }: ContactPanelProps) {
  const query = useQuery(contactQuery(id));
  const { data } = query;
  return (
    <Drawer title={data ? nameOf(data) : contacts.contact} onClose={onClose}>
      <QueryView query={query}>
        {(contact) =>
          contact ? (
            <Details contact={contact} onStopped={onStopped} />
          ) : (
            <EmptyState
              icon="search"
              title={errors.missing(contacts.contact)}
              text={errors.mayBeDeleted}
            />
          )
        }
      </QueryView>
    </Drawer>
  );
}

function Details({ contact, onStopped }: { contact: Contact; onStopped: () => void }) {
  const { id, kind, phone_last4, is_suppressed } = contact;
  const isOwner = useUser().role === "owner";
  const [isStopping, setIsStopping] = useState(false);
  const [result, setResult] = useState("");
  // Their place says that it worked, once stopping has taken them away.
  const [hadButtons] = useState(!is_suppressed);
  return (
    <>
      <div className="stack">
        <div className="details">
          <p className="muted">
            {contacts.kinds[kind]}. {contacts.endsIn(phone_last4)}
          </p>
          <section>
            <h3>{contacts.consent}</h3>
            <dl className="lines">
              {PURPOSES.map((purpose) => (
                <div key={purpose}>
                  <dt>{contacts.consents[purpose]}</dt>
                  <dd>
                    <Consent contact={contact} purpose={purpose} isNamed />
                  </dd>
                </div>
              ))}
            </dl>
            {is_suppressed ? (
              <p className="muted small">{contacts.stoppedNote}</p>
            ) : (
              !mayBeCalled(contact) && <p className="muted small">{contacts.notAgreedToCalls}</p>
            )}
          </section>
          <OptOuts id={id} />
          <LatestOrders id={id} />
          <LatestCalls id={id} />
        </div>
        {hadButtons && (
          <div className="actions">
            <SavedNote text={result} />
            {!is_suppressed && (
              <>
                <Button onClick={() => setIsStopping(true)}>{contacts.suppress}</Button>
                {isOwner && mayBeCalled(contact) && (
                  <Button look="dark" onClick={() => callPeople([contact])}>
                    {contacts.call}
                  </Button>
                )}
              </>
            )}
          </div>
        )}
      </div>
      {isStopping && (
        <StopContacting
          people={[contact]}
          onStopped={onStopped}
          onNote={(text) => afterDrawing(() => setResult(text))}
          onClose={() => setIsStopping(false)}
        />
      )}
    </>
  );
}

/** Left out for the many who never asked. */
function OptOuts({ id }: { id: string }) {
  const query = useQuery(optOutsQuery(id));
  if (query.data?.items.length === 0 || query.isPending) return null;
  return (
    <section>
      <h3>{contacts.optOuts}</h3>
      <QueryView query={query}>
        {({ items }) => (
          <ul className="lines">
            {items.map((said) => (
              <OptOut key={said.call_id} {...said} />
            ))}
          </ul>
        )}
      </QueryView>
    </section>
  );
}

function OptOut({ call_id, started_at, is_certain, quotes }: Schemas["ContactOptOut"]) {
  const words = quotes.map(({ text }) => `“${text}”`).join(" ");
  return (
    <li>
      <span>
        {words}
        <span className="muted small block">
          {!is_certain && `${contacts.mayHaveAsked} `}
          {started_at && `${formatDayTime(started_at)}. `}
          <Link className="text-link" href={href("/calls/:id", { id: call_id })}>
            {contacts.openCall}
          </Link>
        </span>
      </span>
      <PlayButton clip={useOptOutClip(call_id)} name={words} />
    </li>
  );
}

function LatestOrders({ id }: { id: string }) {
  const query = useQuery({
    queryKey: [...ORDERS_KEY, "latest-of-contact", id],
    queryFn: ({ signal }) =>
      // One more, to know whether there are others.
      api("get", "/api/v1/orders", { query: { contact: id, limit: SHOWN + 1 }, signal }),
  });
  return (
    <Latest
      title={contacts.latestOrders}
      query={query}
      none={contacts.noOrders}
      all={{
        label: contacts.seeAllOrders,
        href: urlOf("/orders", { query: { contact: id } }),
      }}
      row={(order) => (
        <>
          <span>
            <Link className="text-link" href={href("/orders/:id", { id: order.id })}>
              {itemsOf(order)}
            </Link>
            <span className="muted small block">{formatDayTime(order.created_at)}</span>
          </span>
          <StageTag {...order} />
        </>
      )}
    />
  );
}

function LatestCalls({ id }: { id: string }) {
  const query = useQuery({
    queryKey: [...CALLS_KEY, "latest-of-contact", id],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/calls", { query: { contact: id, limit: SHOWN + 1 }, signal }),
  });
  return (
    <Latest
      title={contacts.latestCalls}
      query={query}
      none={contacts.noCalls}
      all={{ label: contacts.seeAllCalls, href: urlOf("/calls", { query: { contact: id } }) }}
      row={(call) => (
        <>
          <span>
            <Link className="text-link" href={href("/calls/:id", { id: call.id })}>
              {call.playbook}
            </Link>
            <span className="muted small block">{formatDayTime(timeOf(call))}</span>
          </span>
          <CallStateTag state={call.state} />
        </>
      )}
    />
  );
}

interface LatestProps<Row> {
  title: string;
  query: Parameters<typeof QueryView<{ items: Row[] }>>[0]["query"];
  none: string;
  all: { label: string; href: string };
  row: (row: Row) => ReactNode;
}

function Latest<Row extends { id: string }>({ title, query, none, all, row }: LatestProps<Row>) {
  return (
    <section>
      <h3>{title}</h3>
      <QueryView query={query} loading={<Bones lines={3} />}>
        {({ items }) =>
          items.length === 0 ? (
            <p className="muted">{none}</p>
          ) : (
            <>
              <ul className="lines">
                {items.slice(0, SHOWN).map((each) => (
                  <li key={each.id}>{row(each)}</li>
                ))}
              </ul>
              <p className="muted small">
                {items.length > SHOWN && `${contacts.newest(SHOWN)} `}
                <Link className="text-link" href={all.href} aria-label={all.label}>
                  {contacts.seeAll}
                </Link>
              </p>
            </>
          )
        }
      </QueryView>
    </section>
  );
}
