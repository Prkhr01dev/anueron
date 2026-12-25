import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { Link, useSearchParam } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { BulkBar } from "../../components/BulkBar.tsx";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { Page } from "../../components/Page.tsx";
import { PickButton } from "../../components/PickButton.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { Tag } from "../../components/Tag.tsx";
import { optionsFrom, Toolbar } from "../../components/Toolbar.tsx";
import { useSelection } from "../../components/useSelection.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { describe } from "./describe.ts";
import { CONTACTS_KEY } from "./queries.ts";
import { StopContacting } from "./StopContacting.tsx";

type Contact = Schemas["ContactSummary"];

const { contacts } = strings;
const LIST_ID = "contacts";

const COLUMNS: readonly Column<Contact>[] = [
  {
    key: "name",
    header: contacts.name,
    cell: ({ name }) => name ?? contacts.unnamed,
    phone: "title",
  },
  { key: "kind", header: contacts.kind, cell: ({ kind }) => contacts.kinds[kind] },
  {
    key: "language",
    header: contacts.language,
    cell: ({ language }) => languageName(language),
  },
  {
    key: "phone",
    header: contacts.number,
    cell: ({ kind, phone_last4 }) => (
      <span className="muted">
        {/* On phones the type has no column of its own. */}
        <span className="phone-only">{contacts.kinds[kind]}.</span> {contacts.endsIn(phone_last4)}
      </span>
    ),
    phone: "detail",
  },
  {
    key: "consent",
    header: contacts.consent,
    cell: (contact) => <Permissions {...contact} />,
    phone: "status",
  },
];

export function ContactsPage() {
  // Not in the address: a search can hold a name or the end of a number.
  const [q, setQ] = useState("");
  const [kindParam, setKind] = useSearchParam("kind");
  const [stoppedParam, setStopped] = useSearchParam("stopped");
  const [stopping, setStopping] = useState<[Contact, ...Contact[]] | null>(null);
  const isOwner = useUser().role === "owner";
  const kind = knownKey(contacts.kinds, kindParam);
  const stopped = knownKey(contacts.stoppedChoices, stoppedParam);
  const query = usePages({
    queryKey: [...CONTACTS_KEY, "list", { q, kind, stopped }],
    load: (cursor, signal) =>
      api("get", "/api/v1/contacts", {
        query: {
          ...cursor,
          ...(q && { q }),
          ...(kind && { kind }),
          ...(stopped && { is_suppressed: stopped === "yes" }),
        },
        signal,
      }),
  });
  const selection = useSelection(query.data);
  const [first, ...others] = selection.chosen.filter(({ is_suppressed }) => !is_suppressed);
  return (
    <Page
      title={contacts.title}
      intro={contacts.intro}
      aside={
        isOwner && (
          <Link className="button dark" href="/contacts/import">
            {contacts.import}
          </Link>
        )
      }
    >
      <div className="list-controls">
        <Segmented
          label={contacts.show}
          options={contacts.tabs}
          value={stopped === "yes" ? "stopped" : (kind ?? "")}
          onChange={(tab) => {
            setKind(tab === "stopped" ? "" : tab);
            setStopped(tab === "stopped" ? "yes" : "");
          }}
        />
        <Toolbar
          search={{ label: contacts.search, value: q, onChange: setQ }}
          filters={[
            {
              key: "kind",
              label: contacts.kind,
              value: kind ?? "",
              onChange: setKind,
              options: optionsFrom(contacts.kinds),
            },
            {
              key: "stopped",
              label: contacts.suppressed,
              value: stopped ?? "",
              onChange: setStopped,
              options: optionsFrom(contacts.stoppedChoices),
            },
          ]}
        >
          <PickButton {...selection.picking} />
        </Toolbar>
      </div>
      <div id={LIST_ID} tabIndex={-1}>
        <DataTable
          label={contacts.title}
          columns={COLUMNS}
          query={query}
          empty={q || kind || stopped ? contacts.noMatch : contacts.empty}
          rowName={describe}
          selection={selection.table}
          menu={(contact) => [
            {
              label: contacts.suppress,
              icon: "hang_up",
              tone: "danger",
              onSelect: () => setStopping([contact]),
              ...(contact.is_suppressed && { disabledReason: contacts.alreadyStopped }),
            },
          ]}
        />
      </div>
      <p className="muted small">{contacts.numbersHidden}</p>
      <BulkBar
        count={selection.chosen.length}
        listId={LIST_ID}
        onClear={selection.clear}
        actions={
          first
            ? [
                {
                  label: contacts.suppress,
                  icon: "hang_up",
                  look: "main",
                  onSelect: () => setStopping([first, ...others]),
                },
              ]
            : []
        }
      />
      {stopping && (
        <StopContacting
          people={stopping}
          onStopped={selection.clear}
          onClose={() => setStopping(null)}
        />
      )}
    </Page>
  );
}

function Permissions({ consents, is_suppressed }: Contact) {
  if (is_suppressed) return <Tag tone="danger" text={contacts.suppressed} />;
  if (consents.length === 0) return <Tag text={contacts.noConsent} />;
  return (
    <span className="tags">
      {consents.map((purpose) => (
        <Tag key={purpose} tone="info" text={contacts.consents[purpose]} />
      ))}
    </span>
  );
}

function languageName(language: string | null): string {
  const known = language && knownKey(strings.playbooks.languages, language);
  return known ? strings.playbooks.languages[known] : (language ?? contacts.noLanguage);
}
