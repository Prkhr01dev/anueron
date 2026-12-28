import { Tag } from "../../components/Tag.tsx";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { urlOf, type Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { lengthOf } from "../../components/period.ts";
import { todayInIndia } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { callPeople } from "../runs/handOver.ts";
import { Part, Question, type SectionProps } from "./Block.tsx";
import { listOf, peopleQuery, type Scope } from "./queries.ts";

const { contacts, dashboard } = strings;
const { people } = dashboard;

type Figures = Schemas["PeopleFigures"];
type Person = Pick<Schemas["BestCustomer"], "id" | "name" | "phone_last4">;
type QuietPerson = Schemas["QuietCustomer"];

const SHOWN = 5;

/** Section 5. */
export function WhoToTalkTo({ scope, hasBefore, isOptional }: SectionProps) {
  const query = useQuery(peopleQuery(scope));
  const { data } = query;
  if (isOptional && (data ? !hasPeople(data) : query.isPending)) return null;
  return (
    <Question title={people.title}>
      <Part name={people.part} query={query} lines={6}>
        {(figures) => {
          if (!hasPeople(figures)) return <p className="muted">{people.nobodyBest}</p>;
          const isQuiet = figures.quiet.count > 0;
          const hasOthers = figures.best.length > 0 || hasChanges(figures);
          return (
            <>
              <div className={isQuiet && hasOthers ? "dash-pair" : undefined}>
                {isQuiet && <Quiet quiet={figures.quiet} />}
                {hasOthers && (
                  <div>
                    {figures.best.length > 0 && <Best best={figures.best} scope={scope} />}
                    {hasChanges(figures) && (
                      <Changes figures={figures} scope={scope} hasBefore={hasBefore} />
                    )}
                  </div>
                )}
              </div>
              {(scope.playbook ?? scope.direction) && (
                <p className="faint small">{people.unfiltered}</p>
              )}
            </>
          );
        }}
      </Part>
    </Question>
  );
}

function hasChanges({ new_callers, opt_outs }: Figures): boolean {
  return new_callers > 0 || opt_outs > 0;
}

function hasPeople(figures: Figures): boolean {
  return figures.quiet.count > 0 || figures.best.length > 0 || hasChanges(figures);
}

function Quiet({ quiet: { count, items } }: { quiet: Figures["quiet"] }) {
  // Only an owner may launch calls.
  const isOwner = useUser().role === "owner";
  const [chosen, setChosen] = useState<ReadonlySet<string>>(new Set());
  const [showsAll, setShowsAll] = useState(false);
  const callable = items.filter(({ may_be_called }) => may_be_called);
  const toCall = callable.filter(({ id }) => chosen.has(id));
  const longest = Math.max(1, ...items.map(daysSince));

  function toggle(id: string): void {
    const next = new Set(chosen);
    if (!next.delete(id)) next.add(id);
    setChosen(next);
  }

  return (
    <section aria-label={people.quiet}>
      <div className="dash-sub">
        <h3>{people.quiet}</h3>
        <span className="faint small">{people.quietNote}</span>
      </div>
      <ul className="quiet">
        {items.slice(0, showsAll ? undefined : SHOWN).map((person) => (
          <li key={person.id}>
            {isOwner && person.may_be_called ? (
              <label className="quiet-check">
                <input
                  type="checkbox"
                  checked={chosen.has(person.id)}
                  onChange={() => toggle(person.id)}
                />
                <span className="visually-hidden">{people.choose(nameOf(person))}</span>
              </label>
            ) : (
              <span />
            )}
            <PersonLink person={person} />
            <Gap person={person} longest={longest} />
            {person.may_be_called ? (
              <span className="faint small">{people.ordersBefore(person.orders)}</span>
            ) : (
              <Tag tone="attention" text={people.notCallable} />
            )}
          </li>
        ))}
      </ul>
      <div className="actions">
        {isOwner && callable.length > 0 && (
          <Button
            aria-disabled={toCall.length === 0 || undefined}
            onClick={() => toCall.length > 0 && callPeople(toCall)}
          >
            <Icon name="calls" />
            {toCall.length === 0 ? people.chooseFirst : people.plan(toCall.length)}
          </Button>
        )}
        {items.length > SHOWN && (
          <Button look="bare" aria-expanded={showsAll} onClick={() => setShowsAll(!showsAll)}>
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

function daysSince({ last_ordered_on }: QuietPerson): number {
  return (Date.parse(todayInIndia()) - Date.parse(last_ordered_on)) / 86_400_000;
}

/** Their usual gap, and by how much it is now longer. */
function Gap({ person, longest }: { person: QuietPerson; longest: number }) {
  const now = daysSince(person);
  const usual = person.usual_gap_days;
  return (
    <span className="runway">
      <svg className="meter" viewBox="0 0 100 8" preserveAspectRatio="none" aria-hidden="true">
        <rect className="data not_reached" width={(now / longest) * 100} height="8" />
        <rect
          className="data completed"
          width={(Math.min(usual, now) / longest) * 100}
          height="8"
        />
      </svg>
      <span className="muted small">{people.gap(usual, now)}</span>
    </span>
  );
}

function Best({ best, scope }: { best: Figures["best"]; scope: Scope }) {
  return (
    <section aria-label={people.best}>
      <div className="dash-sub">
        <h3>{people.best}</h3>
      </div>
      <ol className="rank">
        {best.map((person, index) => (
          <li key={person.id}>
            <span className="faint" aria-hidden="true">
              {index + 1}
            </span>
            <PersonLink person={person} scope={scope} />
            <span className="muted">{people.orders(person.orders)}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}

function nameOf({ name, phone_last4 }: Person): string {
  return name ?? `${contacts.unnamed}, ${contacts.endsIn(phone_last4)}`;
}

/** To their orders: those of the period, or all of them. */
function PersonLink({ person, scope }: { person: Person; scope?: Scope }) {
  const extra = { contact: person.id };
  const to = scope ? listOf("/orders", scope, extra) : urlOf("/orders", { query: extra });
  return (
    // Two contacts can share a name, so the digits are always at hand.
    <Link className="person" href={to} title={contacts.endsIn(person.phone_last4)}>
      {nameOf(person)}
    </Link>
  );
}

interface ChangesProps {
  figures: Figures;
  scope: Scope;
  hasBefore: boolean;
}

/** Nobody is not news, and a link to nobody leads nowhere. */
function Changes({ figures, scope, hasBefore }: ChangesProps) {
  const days = { from: scope.days.first, to: scope.days.last };
  const length = hasBefore ? lengthOf(scope.days) : null;
  const linkTo = (event: string) => urlOf("/contacts", { query: { event, ...days } });
  const { new_callers, previous_new_callers, opt_outs, previous_opt_outs } = figures;
  return (
    <p className="muted small dash-changes">
      {new_callers > 0 && (
        <>
          <Link className="text-link" href={linkTo("first_call")}>
            {people.newCallers(new_callers)}
          </Link>{" "}
          {people.newCallersEnd(previous_new_callers, length)}{" "}
        </>
      )}
      {opt_outs > 0 && (
        <>
          <Link className="text-link" href={linkTo("stopped")}>
            {people.optOuts(opt_outs)}
          </Link>{" "}
          {people.optOutsEnd(previous_opt_outs, length)}
        </>
      )}
    </p>
  );
}
