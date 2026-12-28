import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { href } from "../../app/match.ts";
import { Button } from "../../components/Button.tsx";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { Notice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { RecordPage } from "../../components/RecordPage.tsx";
import type { MenuItem } from "../../components/RowMenu.tsx";
import { Section } from "../../components/Section.tsx";
import { toast } from "../../components/toast.ts";
import { formatDateTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { browserCallsQuery } from "../calls/queries.ts";
import { CameOfIt, CameOfItTag } from "../calls/CameOfIt.tsx";
import { describe, nameOf } from "../contacts/describe.ts";
import { Who } from "../contacts/Who.tsx";
import { WhatTheySaid, PlanAgain } from "./AfterRound.tsx";
import { notReachedIn, reachedIn, unknownIn } from "./progress.ts";
import { nextPersonQuery, REFRESH_MS, runQuery, RUNS_KEY } from "./queries.ts";
import { RunBar } from "./RunBar.tsx";
import { RunCall } from "./RunCall.tsx";
import { useBecame } from "./useBecame.ts";
import { PersonStateTag, RunStateTag } from "./RunStateTag.tsx";

type Run = Schemas["RunSummary"];
type Person = Schemas["PersonInRun"];

const { contacts, runs } = strings;
const { run: text } = runs;

export function RunPage({ id }: { id: string }) {
  const query = useQuery(runQuery(id));
  return (
    <RecordPage
      query={query}
      missing={{ name: text.one, list: { href: "/runs", label: runs.title } }}
    >
      {(run) => <RunView run={run} />}
    </RecordPage>
  );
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
      <Section
        title={text.counts[run.state]}
        aside={runs.reached(reachedIn(run.counts), run.people)}
      >
        <RunBar run={run} isLarge />
        {run.state === "live" && <p className="muted small">{text.settling}</p>}
        <About run={run} />
        <Afterwards run={run} />
      </Section>
      <RunPeople run={run} onCall={setCalling} />
      {isStopping && <StopDialog id={run.id} onClose={() => setIsStopping(false)} />}
    </Page>
  );
}

/** What the round is good for now: its answers, and those who were not reached. */
function Afterwards({ run }: { run: Run }) {
  const unknown = unknownIn(run.counts);
  if (reachedIn(run.counts) + notReachedIn(run.counts) + unknown === 0) return null;
  return (
    <div className="after-round">
      {reachedIn(run.counts) > 0 && (
        <p>
          <WhatTheySaid run={run} /> <span className="faint small">{runs.allAnswers}</span>
        </p>
      )}
      {unknown > 0 && <p className="muted small">{runs.unknown(unknown)}</p>}
      <PlanAgain run={run} />
    </div>
  );
}

function About({ run }: { run: Run }) {
  const facts = [
    text.version(run.playbook_version),
    runs.sources[run.source],
    ...(run.stopped_at ? [text.stoppedAt(formatDateTime(run.stopped_at))] : []),
  ];
  return (
    <div className="run-about">
      <p>{facts.join(". ")}.</p>
      {run.message && (
        <p>
          {text.message} “{run.message}”
        </p>
      )}
    </div>
  );
}

function columnsOf(run: Run, became: ReturnType<typeof useBecame>): readonly Column<Person>[] {
  return [
    {
      key: "name",
      header: text.person,
      cell: (person) => (
        <Who name={nameOf(person)}>
          {contacts.kinds[person.kind]}
          {person.name && `, ${contacts.endsIn(person.phone_last4).toLowerCase()}`}
        </Who>
      ),
      phone: "title",
    },
    {
      key: "became",
      header: text.became,
      cell: (person) => {
        if (person.refusal) return runs.refusals[person.refusal];
        const found = became(person);
        return found && <CameOfIt {...found} />;
      },
      phone: "detail",
    },
    {
      key: "state",
      header: text.result,
      cell: (person) => {
        const found = became(person);
        return found ? (
          <CameOfItTag {...found} />
        ) : (
          <PersonStateTag state={person.state} run={run.state} />
        );
      },
      phone: "status",
    },
  ];
}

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
  const became = useBecame(run, query.data ?? []);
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
        columns={columnsOf(run, became)}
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
      isDestructive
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
