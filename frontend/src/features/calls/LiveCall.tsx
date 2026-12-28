import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { announce, moveFocus } from "../../app/announce.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { Section } from "../../components/Section.tsx";
import { Tag } from "../../components/Tag.tsx";
import { cn } from "../../components/ui/cn.ts";
import { strings } from "../../strings/index.ts";
import { planQuery } from "../plan/queries.ts";
import { afterCall } from "./afterCall.ts";
import { CallStage } from "./CallStage.tsx";
import { Speech } from "./Speech.tsx";
import type { Caption } from "./talk.ts";
import { clockTime, LAST_SECONDS, secondsLeft, useElapsedSeconds } from "./timeLeft.ts";
import { CALL_ID, type TestCall } from "./useTestCall.ts";

const { test } = strings.calls;

interface LiveCallProps {
  call: TestCall;
  onEnd: () => void;
  onMute: (isMuted: boolean) => void;
  /** Names the way on after the call, where that is not another call. */
  back?: string;
  onAnother: () => void;
}

export function LiveCall({ call, onEnd, onMute, back, onAnother }: LiveCallProps) {
  const { phase, isMuted, captions, end, connectedAt, planAfter } = call;
  const { data: plan } = useQuery(planQuery);
  const elapsed = useElapsedSeconds(connectedAt);
  const left = plan && secondsLeft(plan.call_minutes, elapsed);
  const isConnected = phase === "connected";
  const isEnding = isConnected && left !== undefined && left <= LAST_SECONDS;
  const progress = end ? afterCall(end, planAfter).sentence : test.phases[phase];
  useEffect(() => announce(progress), [progress]);
  useEffect(() => {
    // The button that was pressed has gone in these two.
    if (phase === "asking" || phase === "ended") moveFocus(CALL_ID);
  }, [phase]);
  // Read out once. The seconds that follow are only to be seen.
  useEffect(() => {
    if (isEnding) announce(test.endsIn(LAST_SECONDS));
  }, [isEnding]);
  const showsEnd = isEnding && !isMuted;
  return (
    <div className="grid items-start gap-5 lg:grid-cols-2">
      <CallStage
        look={isConnected ? "on" : phase === "ended" ? "waiting" : "connecting"}
        head={
          <>
            <h2
              id={CALL_ID}
              tabIndex={-1}
              className="font-sans text-base font-semibold tracking-normal"
            >
              {test.call}
            </h2>
            {/* The stage has the light colours of its words. */}
            <span className="[&_.status]:text-night-soft">
              {isConnected ? (
                <Clock left={left} elapsed={elapsed} />
              ) : (
                <Tag text={test.tags[phase]} />
              )}
            </span>
          </>
        }
      >
        <p className="max-w-md font-heading text-2xl leading-snug">{progress}</p>
        {isConnected && (
          <p role="status" className={showsEnd ? "visually-hidden" : "text-night-soft"}>
            {isMuted ? test.muted : test.unmuted}
          </p>
        )}
        {showsEnd && <p>{test.endsIn(left)}</p>}
        {phase === "ended" ? (
          <Ended call={call} back={back} onAnother={onAnother} />
        ) : (
          <>
            <div className="call-buttons">
              {isConnected && (
                <button type="button" onClick={() => onMute(!isMuted)}>
                  <Icon name={isMuted ? "mic_off" : "mic"} />
                  {isMuted ? test.unmute : test.mute}
                </button>
              )}
              <button
                type="button"
                className="hang-up"
                aria-disabled={phase === "ending" || undefined}
                onClick={() => {
                  if (phase !== "ending") onEnd();
                }}
              >
                <Icon name="hang_up" />
                {test.end}
              </button>
            </div>
            <p className="text-sm text-night-soft">{test.leaving}</p>
          </>
        )}
      </CallStage>
      <Section title={test.captions}>
        <Captions captions={captions} />
        <p className="muted small">{test.captionsHint}</p>
      </Section>
    </div>
  );
}

function Ended({ call, back, onAnother }: Pick<LiveCallProps, "call" | "back" | "onAnother">) {
  const { id, end, planAfter } = call;
  if (!end) return null;
  const { note, next } = afterCall(end, planAfter);
  // The server had opened the call, although nobody could talk yet. A free account pays nothing.
  const mayHaveCost =
    id &&
    planAfter !== undefined &&
    planAfter?.kind !== "free" &&
    (end === "not_connected" || end === "no_microphone");
  const look = id ? "button stage-other" : "button stage-start";
  return (
    <>
      {note && <p className="-mt-3 max-w-md text-night-soft">{note}</p>}
      {mayHaveCost && <p>{test.reserved}</p>}
      <div className="flex flex-wrap justify-center gap-2.5">
        {id && (
          <Link className="button stage-start" href={href("/calls/:id", { id })}>
            {test.open}
          </Link>
        )}
        {(back || next === "another") && (
          <Button className={look} onClick={onAnother}>
            {back ?? test.another}
          </Button>
        )}
        {!back && next === "plans" && (
          <Link className={look} href="/plan">
            {strings.plan.seePlans}
          </Link>
        )}
      </div>
    </>
  );
}

interface ClockProps {
  /** Unknown when the plan could not be loaded. Then the time gone by is shown. */
  left: number | undefined;
  elapsed: number;
}

function Clock({ left, elapsed }: ClockProps) {
  if (left === undefined) {
    return (
      <span className="actions">
        <Tag tone="good" text={test.tags.connected} />
        <span>
          <span className="visually-hidden">{test.elapsed} </span>
          {clockTime(elapsed)}
        </span>
      </span>
    );
  }
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 font-medium text-night-soft tabular-nums",
        left <= LAST_SECONDS && "bg-background font-semibold text-night",
      )}
    >
      <Icon name="clock" look="small" />
      {test.left(clockTime(left))}
    </span>
  );
}

function Captions({ captions }: { captions: Caption[] }) {
  const list = useRef<HTMLOListElement>(null);
  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [captions]);
  return (
    <div role="log" aria-label={test.captions}>
      {captions.length === 0 ? (
        <p className="muted">{test.noCaptions}</p>
      ) : (
        <ol ref={list} className="speech-list captions">
          {captions.map(({ isAgent, text }, index) => (
            <li key={index} className={isAgent ? "agent" : undefined}>
              <Speech isAgent={isAgent} speaker={isAgent ? test.agent : test.you} text={text} />
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
