import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { href } from "../../app/match.ts";
import { Button } from "../../components/Button.tsx";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { Facts } from "../../components/Facts.tsx";
import { Notice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import type { MenuItem } from "../../components/RowMenu.tsx";
import { Section } from "../../components/Section.tsx";
import { toast } from "../../components/toast.ts";
import { formatDateTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { browserCallsQuery } from "../calls/queries.ts";
import { describe } from "../contacts/describe.ts";
import { doneIn } from "./progress.ts";
import { nextPersonQuery, REFRESH_MS, runQuery, RUNS_KEY } from "./queries.ts";
import { RunCall } from "./RunCall.tsx";
import { PersonStateTag, RunStateTag } from "./RunStateTag.tsx";

type Run = Schemas["RunSummary"];
type Person = Schemas["PersonInRun"];

const { calls, contacts, runs } = strings;
const { run: text } = runs;

export function RunPage({ id }: { id: string }) {
  const query = useQuery(runQuery(id));
  return <QueryView query={query}>{(run) => <RunView run={run} />}</QueryView>;
}

function RunView({ run }: { run: Run }) {
  const [calling, setCalling] = useState<Person | null>(null);
  const [isStopping, setIsStopping] = useState(false);
  if (calling) return <RunCall run={run} person={calling} onClose={() => setCalling(null)} />;
  return (
    <Page
      title={run.playbook}
      intro={formatDateTime(run.created_at)}
      back={{ href: "/runs", label: runs.title }}
      aside={
        <>
          <RunStateTag state={run.state} />
          {run.state === "live" && <Button onClick={() => setIsStopping(true)}>{text.stop}</Button>}
        </>
      }
    >
      <div className="two-columns">
        <Section title={text.counts[run.state]} aside={runs.done(doneIn(run.counts), run.people)}>
          <ul className="lines">
            {run.counts.map(({ state, count }) => (
              <li key={state}>
                <PersonStateTag state={state} />
                <b>{count}</b>
              </li>
            ))}
          </ul>
          {run.state === "live" && <p className="muted small">{text.settling}</p>}
        </Section>
        <Section title={text.about}>
          <Facts
            facts={{
              [runs.playbook]: calls.playbook(run.playbook, run.playbook_version),
              [text.how]: runs.sources[run.source],
              [text.message]: run.message ?? text.noMessage,
              [text.stoppedAt]: run.stopped_at && formatDateTime(run.stopped_at),
            }}
          />
        </Section>
      </div>
      <RunPeople run={run} onCall={setCalling} />
      {isStopping && <StopDialog id={run.id} onClose={() => setIsStopping(false)} />}
    </Page>
  );
}

const COLUMNS: readonly Column<Person>[] = [
  {
    key: "name",
    header: text.person,
    cell: ({ name }) => name ?? contacts.unnamed,
    phone: "title",
  },
  { key: "kind", header: text.type, cell: ({ kind }) => contacts.kinds[kind] },
  {
    key: "phone",
    header: contacts.number,
    cell: ({ phone_last4 }) => <span className="muted">{contacts.endsIn(phone_last4)}</span>,
    phone: "detail",
  },
  {
    key: "refusal",
    header: text.why,
    hasValue: ({ refusal }) => refusal !== null,
    cell: ({ refusal }) => refusal && runs.refusals[refusal],
    phone: "detail",
  },
  {
    key: "state",
    header: text.result,
    cell: ({ state }) => <PersonStateTag state={state} />,
    phone: "status",
  },
];

function RunPeople({ run, onCall }: { run: Run; onCall: (person: Person) => void }) {
  const isLive = run.state === "live";
  const query = usePages({
    queryKey: [...RUNS_KEY, "people", run.id],
    // So that the last change is shown after the refreshing has stopped.
    revision: run.state,
    load: (cursor, signal) =>
      api("get", "/api/v1/runs/{run_id}/people", {
        path: { run_id: run.id },
        query: cursor,
        signal,
      }),
    refetchInterval: isLive ? REFRESH_MS : false,
  });
  const { data: following } = useQuery(nextPersonQuery(run));
  // The query keeps the last person it found, also after somebody has stopped the run.
  const next = isLive ? following : null;
  const { data: browserCalls } = useQuery({ ...browserCallsQuery, enabled: Boolean(next) });
  const whyNot = browserCalls?.why_not;
  return (
    <>
      {next && whyNot && <Notice>{whyNot}</Notice>}
      {next && !whyNot && (
        <div className="callout">
          <div>
            <b>{text.next(describe(next))}</b>
            <p className="small">{text.nextHint}</p>
          </div>
          <Button look="dark" onClick={() => onCall(next)}>
            {text.callNext}
          </Button>
        </div>
      )}
      <DataTable
        label={text.people}
        columns={COLUMNS}
        query={query}
        empty={{ icon: "contacts", text: text.noPeople }}
        rowName={describe}
        rowHref={({ call_id: id }) => (id ? href("/calls/:id", { id }) : null)}
        menu={(person) => menuOf(person, whyNot ? null : onCall)}
      />
    </>
  );
}

/** Without `onCall` while no call can start. */
function menuOf(person: Person, onCall: ((person: Person) => void) | null): MenuItem[] {
  return [
    ...(person.can_call && onCall
      ? [{ label: text.call, icon: "calls" as const, onSelect: () => onCall(person) }]
      : []),
    ...(person.call_id
      ? [
          {
            label: text.openCall,
            icon: "eye" as const,
            href: href("/calls/:id", { id: person.call_id }),
          },
        ]
      : []),
  ];
}

function StopDialog({ id, onClose }: { id: string; onClose: () => void }) {
  const client = useQueryClient();
  const refresh = () => client.invalidateQueries({ queryKey: RUNS_KEY });
  return (
    <ConfirmDialog
      title={text.stopTitle}
      text={text.stopText}
      confirm={text.stop}
      send={() => api("post", "/api/v1/runs/{run_id}/stop", { path: { run_id: id } })}
      onSuccess={async () => {
        await refresh();
        toast(text.stopped);
      }}
      onError={refresh}
      onClose={onClose}
    />
  );
}
