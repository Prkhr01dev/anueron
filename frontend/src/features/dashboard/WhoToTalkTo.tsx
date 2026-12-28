import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { urlOf, type Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { Row, RowBones, RowList } from "../../components/Row.tsx";
import { Tag } from "../../components/Tag.tsx";
import { Avatar } from "../../components/ui/Avatar.tsx";
import { todayInIndia } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { whenOf } from "../calls/became.ts";
import { timeOf } from "../calls/callState.ts";
import { NameForm } from "../contacts/NameForm.tsx";
import { callPeople } from "../runs/handOver.ts";
import { Nothing, Panel } from "./Block.tsx";
import { roomFor } from "./figures.ts";
import { listOf, newContactsQuery, peopleQuery, type Scope } from "./queries.ts";

const { came, contacts, dashboard } = strings;
const { people } = dashboard;

type Figures = Schemas["PeopleFigures"];
type Call = Schemas["CallSummary"];
type Contact = Schemas["ContactSummary"];
type QuietPerson = Schemas["QuietCustomer"];

/** One order does not make anybody a regular customer. */
const FEWEST_ORDERS = 2;

interface WhoToTalkToProps {
  scope: Scope;
  /** The newest calls of these days. */
  calls: readonly Call[] | undefined;
}

/** The people for whom somebody can do something, the most urgent first. */
export function WhoToTalkTo({ scope, calls }: WhoToTalkToProps) {
  const query = useQuery(peopleQuery(scope));
  const { data: contactPage } = useQuery(newContactsQuery(scope));
  // Whoever got a name here stays, so that it can be seen in its place.
  const [named, setNamed] = useState<ReadonlySet<string>>(new Set());
  const missed = calls?.filter(({ manager_answered }) => manager_answered === false) ?? [];
  const unnamed = contactPage?.items.filter(({ id, name }) => name === null || named.has(id)) ?? [];
  const regular = query.data?.best.filter(({ orders }) => orders >= FEWEST_ORDERS) ?? [];
  const room = roomFor({
    missed: missed.length,
    unnamed: unnamed.length,
    quiet: query.data?.quiet.items.length ?? 0,
    regular: regular.length,
  });
  const isEmpty = Object.values(room).every((rows) => rows === 0);
  return (
    <Panel
      title={people.title}
      note={query.data && <NewCallers count={query.data.new_callers} scope={scope} />}
      aside={
        <Link className="text-link small" href="/contacts">
          {people.openContacts}
        </Link>
      }
      query={query}
      loading={<RowBones rows={3} />}
      foot={query.data && footOf(query.data, scope)}
    >
      {({ quiet }) => (
        <>
          {isEmpty && <Nothing>{people.nobody}</Nothing>}
          <RowList>
            {missed.slice(0, room.missed).map((call) => (
              <Missed key={call.id} call={call} />
            ))}
            {unnamed.slice(0, room.unnamed).map((contact) => (
              <Unnamed
                key={contact.id}
                contact={contact}
                onNamed={() => setNamed(new Set(named).add(contact.id))}
              />
            ))}
          </RowList>
          {room.quiet > 0 && <Quiet quiet={quiet} shown={room.quiet} />}
          {room.regular > 0 && (
            <>
              <h3 className="rows-head">{people.best}</h3>
              <RowList>
                {regular.slice(0, room.regular).map((person) => (
                  <Row
                    key={person.id}
                    mark={<Avatar name={nameOf(person)} size="row" />}
                    title={nameOf(person)}
                    href={listOf("/orders", scope, { contact: person.id })}
                    end={people.orders(person.orders)}
                  />
                ))}
              </RowList>
            </>
          )}
        </>
      )}
    </Panel>
  );
}

function NewCallers({ count, scope: { days } }: { count: number; scope: Scope }) {
  if (count === 0) return null;
  const query = { event: "first_call", from: days.first, to: days.last };
  return (
    <Link className="quiet-link" href={urlOf("/contacts", { query })}>
      {people.newCallers(count)}
    </Link>
  );
}

/** Nothing when there is nothing to add, or the card would end in an empty line. */
function footOf({ opt_outs }: Figures, { days, playbook, direction }: Scope) {
  const isNarrowed = (playbook ?? direction) !== null;
  if (opt_outs === 0 && !isNarrowed) return undefined;
  const query = { event: "stopped", from: days.first, to: days.last };
  return (
    <>
      {isNarrowed && <span>{people.unfiltered}</span>}
      {opt_outs > 0 && (
        <Link className="quiet-link" href={urlOf("/contacts", { query })}>
          {people.optOuts(opt_outs)}
        </Link>
      )}
    </>
  );
}

function Missed({ call }: { call: Call }) {
  return (
    <Row
      mark={<Avatar name={call.contact_name} size="row" />}
      title={call.contact_name}
      sub={people.wantedManager}
      href={href("/calls/:id", { id: call.id })}
      end={
        <>
          <Tag tone="attention" icon="calls" text={came.callBack} />
          <time dateTime={timeOf(call)}>{whenOf(call, false)}</time>
        </>
      }
    />
  );
}

function Unnamed({ contact, onNamed }: { contact: Contact; onNamed: () => void }) {
  const { id, name, phone_last4 } = contact;
  const phone = contacts.phone(phone_last4);
  const titleId = `person-${id}`;
  return (
    <Row
      mark={<Avatar name={name ?? phone} size="row" />}
      title={name ?? phone}
      titleId={titleId}
      sub={people.firstCall}
      end={<NameForm id={id} name={name} who={phone} titleId={titleId} onSaved={onNamed} />}
    />
  );
}

/** Whoever ordered before and has not for longer than usual. An owner can plan calls to them. */
function Quiet({ quiet: { count, items }, shown }: { quiet: Figures["quiet"]; shown: number }) {
  const isOwner = useUser().role === "owner";
  const [chosen, setChosen] = useState<ReadonlySet<string>>(new Set());
  const [showsAll, setShowsAll] = useState(false);
  const callable = items.filter(({ may_be_called }) => may_be_called);
  const toCall = callable.filter(({ id }) => chosen.has(id));

  function toggle(id: string): void {
    const next = new Set(chosen);
    if (!next.delete(id)) next.add(id);
    setChosen(next);
  }

  return (
    <section aria-label={people.quiet}>
      <h3 className="rows-head">
        {people.quiet} <span className="faint small">{people.quietNote}</span>
      </h3>
      <RowList>
        {items.slice(0, showsAll ? undefined : shown).map((person) => (
          <QuietRow
            key={person.id}
            person={person}
            isChosen={chosen.has(person.id)}
            onToggle={isOwner && person.may_be_called ? () => toggle(person.id) : null}
          />
        ))}
      </RowList>
      <div className="rows-foot actions">
        {isOwner && callable.length > 0 && (
          <Button
            size="small"
            aria-disabled={toCall.length === 0 || undefined}
            onClick={() => toCall.length > 0 && callPeople(toCall)}
          >
            <Icon name="calls" look="small" />
            {toCall.length === 0 ? people.chooseFirst : people.plan(toCall.length)}
          </Button>
        )}
        {items.length > shown && (
          <Button
            size="small"
            look="bare"
            aria-expanded={showsAll}
            onClick={() => setShowsAll(!showsAll)}
          >
            {showsAll ? dashboard.showFewer : dashboard.showAll(items.length)}
          </Button>
        )}
        {count > items.length && (
          <span className="faint small">{people.shown(items.length, count)}</span>
        )}
      </div>
    </section>
  );
}

interface QuietRowProps {
  person: QuietPerson;
  isChosen: boolean;
  /** Null when this person or this member of staff cannot plan a call. */
  onToggle: (() => void) | null;
}

function QuietRow({ person, isChosen, onToggle }: QuietRowProps) {
  const name = nameOf(person);
  const now = (Date.parse(todayInIndia()) - Date.parse(person.last_ordered_on)) / 86_400_000;
  return (
    <Row
      mark={
        <>
          {onToggle && (
            <label className="row-check">
              <input type="checkbox" checked={isChosen} onChange={onToggle} />
              <span className="visually-hidden">{people.choose(name)}</span>
            </label>
          )}
          <Avatar name={name} size="row" />
        </>
      }
      title={name}
      href={urlOf("/orders", { query: { contact: person.id } })}
      sub={people.gap(person.usual_gap_days, now)}
      end={
        person.may_be_called ? (
          people.ordersBefore(person.orders)
        ) : (
          <Tag tone="attention" text={people.notCallable} />
        )
      }
    />
  );
}

function nameOf({ name, phone_last4 }: Pick<QuietPerson, "name" | "phone_last4">): string {
  return name ?? contacts.phone(phone_last4);
}
