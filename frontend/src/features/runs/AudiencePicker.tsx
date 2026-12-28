import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { moveFocus } from "../../app/announce.ts";
import { Link } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { Icon } from "../../components/Icon.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { Tag } from "../../components/Tag.tsx";
import { RadioCards } from "../../components/ui/RadioCards.tsx";
import { optionsFrom, Toolbar } from "../../components/Toolbar.tsx";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { callableFirst, mayBeCalled } from "../contacts/agreed.ts";
import { describe, nameOf } from "../contacts/describe.ts";
import { CONTACTS_KEY } from "../contacts/queries.ts";
import { choose, type Filter, type Person, type Way } from "./audience.ts";

type Contact = Schemas["ContactSummary"];

const { contacts } = strings;
const { plan } = strings.runs;
const CHOSEN_ID = "chosen-people";

const HINTS: Record<Way, string> = {
  everyone: plan.everyoneHint,
  filter: plan.filterHint,
  chosen: plan.chosenHint,
};

const COLUMNS: readonly Column<Contact>[] = [
  {
    key: "name",
    header: contacts.name,
    cell: (contact) => (
      <span className={mayBeCalled(contact) ? undefined : "text-faint"}>
        <PlainText text={nameOf(contact)} />
      </span>
    ),
    phone: "title",
  },
  { key: "kind", header: contacts.kind, cell: ({ kind }) => contacts.kinds[kind] },
  {
    key: "phone",
    header: contacts.number,
    cell: ({ phone_last4 }) => (
      <span className="muted no-wrap">{contacts.endsIn(phone_last4)}</span>
    ),
    phone: "detail",
  },
  {
    key: "consent",
    header: contacts.consents.ai_call,
    cell: (contact) => <MayBeCalled contact={contact} />,
    phone: "status",
  },
];

/** Whoever cannot be called is left out by the server too, whether chosen here or not. */
function MayBeCalled({ contact }: { contact: Contact }) {
  if (mayBeCalled(contact)) return <Tag tone="good" text={contacts.mayBeCalled} />;
  const { suppressed, no_consent } = strings.runs.review.exclusions;
  return <Tag text={contact.is_suppressed ? suppressed : no_consent} />;
}

interface AudiencePickerProps {
  way: Way;
  onWay: (way: Way) => void;
  filter: Filter;
  onFilter: (filter: Filter) => void;
  chosen: readonly Person[];
  onChosen: (chosen: readonly Person[]) => void;
}

export function AudiencePicker(props: AudiencePickerProps) {
  const { way, onWay, filter, onFilter } = props;
  return (
    <>
      <RadioCards
        label={plan.who}
        isLabelHidden
        className="sm:grid-cols-3"
        options={(["chosen", "filter", "everyone"] as const).map((value) => ({
          value,
          label: plan.ways[value],
          text: HINTS[value],
        }))}
        value={way}
        onChange={onWay}
      />
      {way !== "everyone" && (
        <Toolbar
          search={{
            label: contacts.search,
            value: filter.q,
            onChange: (q) => onFilter({ ...filter, q }),
          }}
          filters={[
            {
              key: "kind",
              label: contacts.kind,
              value: filter.kind ?? "",
              onChange: (kind) => onFilter({ ...filter, kind: knownKey(contacts.kinds, kind) }),
              options: optionsFrom(contacts.kinds),
            },
          ]}
        />
      )}
      {way === "chosen" && <Chooser {...props} />}
    </>
  );
}

function Chooser({ filter, chosen, onChosen }: AudiencePickerProps) {
  const { q, kind } = filter;
  const query = usePages({
    queryKey: [...CONTACTS_KEY, "list", { q, kind, stopped: null }],
    load: (cursor, signal) =>
      api("get", "/api/v1/contacts", {
        query: { ...cursor, ...(q && { q }), ...(kind && { kind }) },
        signal,
      }),
  });
  const shown = query.data ?? [];
  const chosenIds = new Set(chosen.map(({ id }) => id));
  return (
    <>
      <DataTable
        label={contacts.title}
        columns={COLUMNS}
        query={{ ...query, data: query.data && callableFirst(query.data) }}
        empty={
          q || kind
            ? { icon: "search", title: contacts.noMatch, text: strings.common.noMatchHint }
            : {
                icon: "contacts",
                title: contacts.empty.title,
                text: contacts.emptyForOwner,
                children: (
                  <Link className="button" href="/contacts/import">
                    {contacts.import}
                  </Link>
                ),
              }
        }
        rowName={describe}
        selection={{
          ids: new Set(shown.map(({ id }) => id).filter((id) => chosenIds.has(id))),
          onChange: (ticked) => onChosen(choose(chosen, shown, ticked)),
          isPicking: true,
        }}
      />
      <div className="split">
        <h3 id={CHOSEN_ID} tabIndex={-1} role="status">
          {plan.chosen(chosen.length)}
        </h3>
        {chosen.length > 0 && (
          <Button
            onClick={() => {
              onChosen([]);
              moveFocus(CHOSEN_ID);
            }}
          >
            {plan.clear}
          </Button>
        )}
      </div>
      {chosen.length > 0 && (
        <ul className="picks chosen-people" aria-labelledby={CHOSEN_ID}>
          {chosen.map((person) => (
            <li key={person.id}>
              <button
                type="button"
                className="pill"
                aria-label={plan.remove(describe(person))}
                onClick={() => {
                  onChosen(chosen.filter(({ id }) => id !== person.id));
                  moveFocus(CHOSEN_ID);
                }}
              >
                <PlainText text={nameOf(person)} />
                <Icon name="close" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
