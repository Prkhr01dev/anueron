import { useState } from "react";
import { api, urlOf, type Schemas } from "../../api/client.ts";
import { toast } from "../../components/toast.ts";
import { useDownload } from "../../components/useDownload.ts";
import { usePages } from "../../api/usePages.ts";
import { Link, useOpened, useSearchParam } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { BulkBar } from "../../components/BulkBar.tsx";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { DownloadButton } from "../../components/DownloadButton.tsx";
import { clearAll, hasAtMost, noMatch } from "../../components/emptyList.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { PickButton } from "../../components/PickButton.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { Tag } from "../../components/Tag.tsx";
import { optionsFrom, Toolbar, type Filter } from "../../components/Toolbar.tsx";
import { useLinkedDays } from "../../components/useLinkedDays.ts";
import { useSelection } from "../../components/useSelection.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { callPeople } from "../runs/handOver.ts";
import { consentOf, mayBeCalled } from "./agreed.ts";
import { ContactPanel } from "./ContactPanel.tsx";
import { describe, nameOf } from "./describe.ts";
import { NameForm } from "./NameForm.tsx";
import { CONTACTS_KEY } from "./queries.ts";
import { StopContacting } from "./StopContacting.tsx";
import { Who } from "./Who.tsx";

type Contact = Schemas["ContactSummary"];

const { contacts, runs } = strings;
const LIST_ID = "contacts";

const COLUMNS: readonly Column<Contact>[] = [
  {
    key: "name",
    header: contacts.name,
    cell: (contact) => (
      <Who name={nameOf(contact)}>
        {contacts.kinds[contact.kind]}
        {/* Without a name, the digits stand above already. */}
        {contact.name && `, ${contacts.endsIn(contact.phone_last4).toLowerCase()}`}
      </Who>
    ),
    phone: "title",
  },
  {
    key: "language",
    header: contacts.language,
    hasValue: ({ language }) => language !== null,
    cell: ({ language }) => (language ? languageName(language) : ""),
  },
  {
    key: "consent",
    header: contacts.consent,
    cell: (contact) => <Tag {...consentOf(contact)} />,
    phone: "detail",
  },
  {
    key: "naming",
    header: contacts.nameless,
    hasValue: ({ name }) => name === null,
    cell: (contact) =>
      contact.name === null && (
        <NameForm
          id={contact.id}
          name={null}
          who={nameOf(contact)}
          titleId={contact.id}
          onSaved={() => toast(strings.naming.saved)}
        />
      ),
    phone: "detail",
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
  const { id, open, close } = useOpened("id");
  const [stopping, setStopping] = useState<[Contact, ...Contact[]] | null>(null);
  const isOwner = useUser().role === "owner";
  const kind = knownKey(contacts.kinds, kindParam);
  const stopped = knownKey(contacts.stoppedChoices, stoppedParam);
  const filters = {
    ...(q && { q }),
    ...(kind && { kind }),
    ...(stopped && { is_suppressed: stopped === "yes" }),
    ...(event === "first_call" && { first_call_from: from, first_call_to: to }),
    ...(event === "stopped" && { stopped_from: from, stopped_to: to }),
  };
  const query = usePages({
    queryKey: [...CONTACTS_KEY, "list", { q, kind, stopped, event, from, to }],
    load: (cursor, signal) =>
      api("get", "/api/v1/contacts", {
        query: { ...cursor, ...filters },
        signal,
      }),
  });
  const selection = useSelection(query.data, query);
  const excel = useDownload("/api/v1/contacts/export.xlsx");
  const [first, ...others] = selection.chosen.filter(({ is_suppressed }) => !is_suppressed);
  const callable = selection.chosen.filter(mayBeCalled);
  const isFiltered = Boolean(q || kind || stopped || event);
  const isEmpty = hasAtMost(0, query, isFiltered);
  const choices: Filter[] = [
    ...(event ? linked.filters : []),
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
  ];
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
        isOwner &&
        !isEmpty && (
          <Link className="button dark" href="/contacts/import">
            {contacts.import}
          </Link>
        )
      }
    >
      {!isEmpty && (
        <Toolbar search={{ label: contacts.search, value: q, onChange: setQ }} filters={choices}>
          <DownloadButton isBusy={excel.isBusy} onClick={() => excel.submit(filters)} />
          <PickButton {...selection.picking} />
        </Toolbar>
      )}
      <ErrorNotice error={excel.error} />
      <div id={LIST_ID} tabIndex={-1}>
        <DataTable
          label={contacts.title}
          columns={COLUMNS}
          query={query}
          empty={
            isFiltered
              ? noMatch(contacts.noMatch, LIST_ID, () => {
                  setQ("");
                  clearAll(choices);
                })
              : {
                  isPage: true,
                  ...contacts.empty,
                  ...(isOwner && {
                    text: contacts.emptyForOwner,
                    children: (
                      <Link className="button dark" href="/contacts/import">
                        {contacts.import}
                      </Link>
                    ),
                  }),
                }
          }
          rowName={describe}
          onOpen={(contact) => open(contact.id)}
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
            ...(isOwner && mayBeCalled(contact)
              ? [
                  {
                    label: runs.callThis,
                    icon: "calls" as const,
                    onSelect: () => callPeople([contact]),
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
      {!isEmpty && <p className="muted small">{contacts.numbersHidden}</p>}
      <BulkBar
        count={selection.chosen.length}
        listId={LIST_ID}
        hasOtherPages={selection.hasOtherPages}
        onClear={selection.clear}
        actions={[
          excel.actionFor(selection.chosen),
          ...(isOwner && callable.length > 0
            ? [
                {
                  label:
                    callable.length === selection.chosen.length
                      ? runs.callThese
                      : runs.callAgreed(callable.length),
                  icon: "calls" as const,
                  look: "main" as const,
                  onSelect: () => callPeople(callable),
                },
              ]
            : []),
          ...(first
            ? [
                {
                  label: contacts.suppress,
                  icon: "hang_up",
                  onSelect: () => setStopping([first, ...others]),
                } as const,
              ]
            : []),
        ]}
      />
      {id && <ContactPanel id={id} onStopped={selection.clear} onClose={close} />}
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
