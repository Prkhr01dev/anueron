import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, urlOf, type Schemas } from "../../api/client.ts";
import { afterDrawing } from "../../app/announce.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Bones } from "../../components/Bones.tsx";
import { Button } from "../../components/Button.tsx";
import { Drawer } from "../../components/Drawer.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { SavedNote } from "../../components/SavedNote.tsx";
import { Timeline, type Moment } from "../../components/Timeline.tsx";
import { Avatar } from "../../components/ui/Avatar.tsx";
import { formatDayTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { becameOf, useRequestsOf, type Requests } from "../calls/became.ts";
import { timeOf } from "../calls/callState.ts";
import { CameOfIt, CameOfItTag } from "../calls/CameOfIt.tsx";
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
import { NameForm } from "./NameForm.tsx";
import { contactQuery, optOutsQuery } from "./queries.ts";
import { StopContacting } from "./StopContacting.tsx";

type Contact = Schemas["ContactSummary"];

const { contacts, errors } = strings;
const SHOWN = 5;
const NAME_ID = "contact-name";
const PURPOSES = ["ai_call", "whatsapp"] as const;

interface ContactPanelProps {
  id: string;
  onStopped: () => void;
  onClose: () => void;
}

/** One person: what they agreed to, and what happened with them lately. */
export function ContactPanel({ id, onStopped, onClose }: ContactPanelProps) {
  const query = useQuery(contactQuery(id));
  return (
    <Drawer title={contacts.contact} onClose={onClose}>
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

/** Who it is, and the way to give or correct their name. */
function Head({ contact }: { contact: Contact }) {
  const { id, name, kind, phone_last4 } = contact;
  const shown = nameOf(contact);
  return (
    <div className="contact-head">
      <Avatar name={shown} size="lg" />
      <div>
        <h3 id={NAME_ID} tabIndex={-1}>
          <PlainText text={shown} />
        </h3>
        <p className="muted small">
          {contacts.kinds[kind]}
          {name && `, ${contacts.endsIn(phone_last4).toLowerCase()}`}
        </p>
      </div>
      <NameForm
        id={id}
        name={name}
        who={contacts.phone(phone_last4)}
        titleId={NAME_ID}
        mayChange
        mayRemove
      />
    </div>
  );
}

function Details({ contact, onStopped }: { contact: Contact; onStopped: () => void }) {
  const { id, is_suppressed } = contact;
  const isOwner = useUser().role === "owner";
  const [isStopping, setIsStopping] = useState(false);
  const [result, setResult] = useState("");
  // Their place says that it worked, once stopping has taken them away.
  const [hadButtons] = useState(!is_suppressed);
  return (
    <>
      <div className="stack">
        <div className="details">
          <Head contact={contact} />
          <section>
            <h3>{contacts.consent}</h3>
            <dl className="lines">
              {PURPOSES.map((purpose) => (
                <div key={purpose}>
                  <dt>{contacts.consents[purpose]}</dt>
                  <dd>
                    <Consent contact={contact} purpose={purpose} />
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
          <Lately id={id} />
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

/** Calls and orders of one person together, by day. One that fails does not take the other away. */
function Lately({ id }: { id: string }) {
  const calls = useQuery({
    queryKey: [...CALLS_KEY, "latest-of-contact", id],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/calls", { query: { contact: id, limit: SHOWN }, signal }),
  });
  const orders = useQuery({
    queryKey: [...ORDERS_KEY, "latest-of-contact", id],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/orders", { query: { contact: id, limit: SHOWN }, signal }),
  });
  const requests = useRequestsOf(calls.data?.items);
  const isComplete = calls.data !== undefined && orders.data !== undefined;
  const moments = [
    ...(calls.data?.items ?? []).map((call) => callMoment(call, requests)),
    ...(orders.data?.items ?? []).map(orderMoment),
  ].toSorted((one, other) => Date.parse(other.at) - Date.parse(one.at));
  return (
    <section>
      <h3>{contacts.happened}</h3>
      {/* Each says for itself what could not be loaded. The rows of both stand below. */}
      <QueryView query={calls} loading={<Bones lines={3} />}>
        {() => null}
      </QueryView>
      <QueryView query={orders} loading={null}>
        {() => null}
      </QueryView>
      {moments.length > 0 && (
        <div className="contact-lately">
          <Timeline label={contacts.happened} moments={moments} />
        </div>
      )}
      {isComplete && moments.length === 0 ? (
        <p className="muted">{contacts.nothingHappened}</p>
      ) : (
        <p className="contact-more small">
          <Link className="text-link" href={urlOf("/calls", { query: { contact: id } })}>
            {contacts.seeAllCalls}
          </Link>
          <Link className="text-link" href={urlOf("/orders", { query: { contact: id } })}>
            {contacts.seeAllOrders}
          </Link>
        </p>
      )}
    </section>
  );
}

function callMoment(call: Schemas["CallSummary"], requests: Requests): Moment {
  const became = becameOf(call, requests);
  return {
    id: call.id,
    at: timeOf(call),
    icon: "calls",
    needsAttention: call.manager_answered === false,
    title: call.playbook,
    text: <CameOfIt call={call} became={became} />,
    tag: <CameOfItTag call={call} became={became} />,
    href: href("/calls/:id", { id: call.id }),
  };
}

function orderMoment(order: Schemas["OrderDetail"]): Moment {
  return {
    id: order.id,
    at: order.created_at,
    icon: "orders",
    title: itemsOf(order),
    tag: <StageTag {...order} />,
    href: href("/orders/:id", { id: order.id }),
  };
}
