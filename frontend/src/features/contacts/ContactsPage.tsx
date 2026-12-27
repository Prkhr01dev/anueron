import { useState } from "react";
import { api, urlOf, type Schemas } from "../../api/client.ts";
import { useDownload } from "../../components/useDownload.ts";
import { usePages } from "../../api/usePages.ts";
import { Link, useSearchParam } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { BulkBar } from "../../components/BulkBar.tsx";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { DownloadButton } from "../../components/DownloadButton.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { PickButton } from "../../components/PickButton.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { optionsFrom, Toolbar } from "../../components/Toolbar.tsx";
import { useLinkedDays } from "../../components/useLinkedDays.ts";
import { useSelection } from "../../components/useSelection.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { callPeople } from "../runs/handOver.ts";
import { Consent } from "./Consent.tsx";
import { describe } from "./describe.ts";
import { CONTACTS_KEY } from "./queries.ts";
import { StopContacting } from "./StopContacting.tsx";

type Contact = Schemas["ContactSummary"];

const { contacts, runs } = strings;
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
    cell: ({ language }) =>
      language ? languageName(language) : <span className="faint">{contacts.noLanguage}</span>,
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
    key: "ai_call",
    header: contacts.consents.ai_call,
    cell: (contact) => <Consent contact={contact} purpose="ai_call" />,
    phone: "start",
  },
  {
    key: "whatsapp",
    header: contacts.consents.whatsapp,
    cell: (contact) => <Consent contact={contact} purpose="whatsapp" />,
    phone: "end",
  },
];

export function ContactsPage() {
  // Not in the address: a search can hold a name or the end of a number.
  const [q, setQ] = useState("");
  const [kindParam, setKind] = useSearchParam("kind");
  const [stoppedParam, setStopped] = useSearchParam("stopped");
  const [eventParam, setEvent] = useSearchParam("event");
  const event = knownKey(contacts.events, eventParam);
  const linked = useLinkedDays();
  const { from, to } = linked.days;
  // From a link to one person.
  const [id, setId] = useSearchParam("id");
  const [stopping, setStopping] = useState<[Contact, ...Contact[]] | null>(null);
  const isOwner = useUser().role === "owner";
  const kind = knownKey(contacts.kinds, kindParam);
  const stopped = knownKey(contacts.stoppedChoices, stoppedParam);
  const filters = {
    ...(q && { q }),
    ...(id && { id: [id] }),
    ...(kind && { kind }),
    ...(stopped && { is_suppressed: stopped === "yes" }),
    ...(event === "first_call" && { first_call_from: from, first_call_to: to }),
    ...(event === "stopped" && { stopped_from: from, stopped_to: to }),
  };
  const query = usePages({
    queryKey: [...CONTACTS_KEY, "list", { id, q, kind, stopped, event, from, to }],
    load: (cursor, signal) =>
      api("get", "/api/v1/contacts", {
        query: { ...cursor, ...filters },
        signal,
      }),
  });
  const selection = useSelection(query.data, query);
  const excel = useDownload("/api/v1/contacts/export.xlsx");
  const [first, ...others] = selection.chosen.filter(({ is_suppressed }) => !is_suppressed);
  return (
    <Page
      title={contacts.title}
      intro={contacts.intro}
      views={
        <Segmented
          look="views"
          label={contacts.show}
          options={contacts.tabs}
          value={stopped === "yes" ? "stopped" : (kind ?? "")}
          onChange={(tab) => {
            setKind(tab === "stopped" ? "" : tab);
            setStopped(tab === "stopped" ? "yes" : "");
          }}
        />
      }
      aside={
        isOwner && (
          <Link className="button dark" href="/contacts/import">
            {contacts.import}
          </Link>
        )
      }
    >
      <Toolbar
        search={{ label: contacts.search, value: q, onChange: setQ }}
        filters={[
          ...(event ? linked.filters : []),
          {
            key: "id",
            type: "fixed",
            label: contacts.contact,
            value: id,
            // The address holds only an ID, and the row shows the name.
            shown: contacts.onePerson,
            onChange: setId,
          },
          {
            key: "event",
            type: "fixed",
            label: contacts.event,
            value: event ?? "",
            shown: event ? contacts.events[event] : "",
            onChange: setEvent,
          },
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
        <DownloadButton isBusy={excel.isBusy} onClick={() => excel.submit(filters)} />
        <PickButton {...selection.picking} />
      </Toolbar>
      <ErrorNotice error={excel.error} />
      <div id={LIST_ID} tabIndex={-1}>
        <DataTable
          label={contacts.title}
          columns={COLUMNS}
          query={query}
          empty={
            id || q || kind || stopped || event
              ? { icon: "search", title: contacts.noMatch, text: strings.common.noMatchHint }
              : {
                  icon: "contacts",
                  ...contacts.empty,
                  ...(isOwner && {
                    text: contacts.emptyForOwner,
                    children: (
                      <Link className="button" href="/contacts/import">
                        {contacts.import}
                      </Link>
                    ),
                  }),
                }
          }
          rowName={describe}
          selection={selection.table}
          menu={(contact) => [
            {
              label: contacts.theirOrders,
              icon: "orders",
              href: urlOf("/orders", { query: { contact: contact.id } }),
            },
            {
              label: contacts.theirCalls,
              icon: "history",
              href: urlOf("/calls", { query: { contact: contact.id } }),
            },
            excel.actionFor([contact]),
            ...(isOwner
              ? [
                  {
                    label: runs.callThis,
                    icon: "calls" as const,
                    onSelect: () => callPeople([contact]),
                    ...(contact.is_suppressed && { disabledReason: contacts.alreadyStopped }),
                  },
                ]
              : []),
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
        hasOtherPages={selection.hasOtherPages}
        onClear={selection.clear}
        actions={[
          excel.actionFor(selection.chosen),
          ...(first
            ? [
                ...(isOwner
                  ? [
                      {
                        label: runs.callThese,
                        icon: "calls" as const,
                        look: "main" as const,
                        onSelect: () => callPeople([first, ...others]),
                      },
                    ]
                  : []),
                {
                  label: contacts.suppress,
                  icon: "hang_up",
                  onSelect: () => setStopping([first, ...others]),
                } as const,
              ]
            : []),
        ]}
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

function languageName(language: string): string {
  const known = knownKey(strings.playbooks.languages, language);
  return known ? strings.playbooks.languages[known] : language;
}
