import { useQuery } from "@tanstack/react-query";
import { useRef } from "react";
import type { Schemas } from "../../api/client.ts";
import { useSearchParam } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Facts } from "../../components/Facts.tsx";
import { Notice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Section } from "../../components/Section.tsx";
import { formatDateTime, formatDuration, formatPaise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { CapturedValues } from "../evidence/CapturedValues.tsx";
import { CallStateTag } from "./CallStateTag.tsx";
import { isBeingRead, isLive, isSettling } from "./callState.ts";
import { callQuery } from "./queries.ts";
import { Recording } from "./Recording.tsx";
import { Transcript } from "./Transcript.tsx";

const { calls, evidence } = strings;
const REFRESH_MS = 4_000;

type Call = Schemas["CallDetail"];

export function CallPage({ id }: { id: string }) {
  const query = useQuery({
    ...callQuery(id),
    refetchInterval: ({ state }) => (state.data && isUnfinished(state.data) ? REFRESH_MS : false),
  });
  return <QueryView query={query}>{(call) => <CallView call={call} />}</QueryView>;
}

function isUnfinished(call: Call): boolean {
  return isSettling(call) || isBeingRead(call);
}

function CallView({ call }: { call: Call }) {
  const { playbook, state, failed_job } = call;
  return (
    <Page
      title={playbook}
      intro={formatDateTime(call.started_at ?? call.created_at)}
      back={{ href: "/calls", label: calls.title }}
      aside={<CallStateTag state={state} />}
    >
      {isUnfinished(call) && <Notice>{calls.settling}</Notice>}
      {state === "dial_unknown" && <Notice tone="danger">{calls.outcomeUnknown}</Notice>}
      {failed_job && (
        <Notice tone="danger">
          <p>{calls.failed(failed_job.kind, failed_job.error)}</p>
          <p className="muted">{calls.failureCode(failed_job.error)}</p>
        </Notice>
      )}
      <Section title={calls.about}>
        <About call={call} />
      </Section>
      <Section title={evidence.title}>
        {isUnfinished(call) && call.values.length === 0 ? (
          <p className="muted">{evidence.later}</p>
        ) : (
          <CapturedValues callId={call.id} values={call.values} />
        )}
      </Section>
      <Conversation call={call} />
    </Page>
  );
}

function About({ call }: { call: Call }) {
  const { started_at, ended_at, cost_paise } = call;
  const cost = cost_paise === null ? null : formatPaise(cost_paise);
  return (
    <Facts
      facts={{
        [calls.playbookLabel]: calls.playbook(call.playbook, call.playbook_version),
        [calls.direction]: calls.directions[call.direction],
        [calls.source]: calls.sources[call.source],
        [calls.started]: started_at ? formatDateTime(started_at) : calls.notStarted,
        [calls.length]:
          started_at && ended_at
            ? formatDuration(Date.parse(ended_at) - Date.parse(started_at))
            : null,
        // Until a call ends, the server keeps the most it could cost.
        [calls.cost]: cost && (isLive(call.state) ? calls.upTo(cost) : cost),
      }}
    />
  );
}

function Conversation({ call }: { call: Call }) {
  const [line] = useSearchParam("line");
  const isOwner = useUser().role === "owner";
  const audio = useRef<HTMLAudioElement>(null);
  const missingRecording = isSettling(call) ? calls.recordingLater : calls.noRecording;
  const mayPlay = isOwner && call.recording_ms !== null;

  function playFrom(ms: number): void {
    if (!audio.current) return;
    audio.current.currentTime = ms / 1000;
    // A failure to play is shown by the player itself.
    audio.current.play().catch(() => undefined);
  }

  return (
    <>
      <Section title={calls.recording}>
        {mayPlay ? (
          <Recording ref={audio} callId={call.id} />
        ) : (
          <p className="muted">
            {call.recording_ms === null ? missingRecording : calls.ownersListen}
          </p>
        )}
      </Section>
      <Section title={calls.transcript}>
        {call.transcript.length > 0 ? (
          <Transcript
            lines={call.transcript}
            linkedLine={line}
            onPlay={mayPlay ? playFrom : undefined}
          />
        ) : (
          <p className="muted">{isSettling(call) ? calls.transcriptLater : calls.noTranscript}</p>
        )}
      </Section>
    </>
  );
}
