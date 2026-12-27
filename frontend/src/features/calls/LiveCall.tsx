import { useEffect, useRef, useState } from "react";
import { announce } from "../../app/announce.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { Section } from "../../components/Section.tsx";
import { Tag } from "../../components/Tag.tsx";
import { formatPosition } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { CallStage } from "./CallStage.tsx";
import { Speech } from "./Speech.tsx";
import type { Caption } from "./talk.ts";
import { CALL_ID, type TestCall } from "./useTestCall.ts";

const { test } = strings.calls;

interface LiveCallProps {
  call: TestCall;
  onEnd: () => void;
  onMute: (isMuted: boolean) => void;
  /** What the button after the call says. */
  another?: string;
  onAnother: () => void;
}

export function LiveCall({
  call,
  onEnd,
  onMute,
  another = test.another,
  onAnother,
}: LiveCallProps) {
  const { phase, isMuted, captions, end } = call;
  const isConnected = phase === "connected";
  const progress = end ? test.ends[end] : test.phases[phase];
  // The button that was pressed has gone in these two.
  const focusOn = phase === "asking" || phase === "ended" ? CALL_ID : undefined;
  useEffect(() => announce(progress, focusOn), [progress, focusOn]);
  return (
    <div className="grid items-start gap-5 lg:grid-cols-2">
      <CallStage
        look={isConnected ? "on" : phase === "ended" ? "waiting" : "connecting"}
        head={
          <>
            <h2
              id={CALL_ID}
              tabIndex={-1}
              className="font-sans text-sm font-semibold tracking-normal"
            >
              {test.call}
            </h2>
            {/* The stage has the light colours of its words. */}
            <span className="[&_.status]:text-night-soft">
              {isConnected ? <Elapsed /> : <Tag text={test.tags[phase]} />}
            </span>
          </>
        }
      >
        <p className="max-w-md font-heading text-2xl leading-snug">{progress}</p>
        {isConnected && (
          <p role="status" className="text-night-soft">
            {isMuted ? test.muted : test.unmuted}
          </p>
        )}
        {phase === "ended" ? (
          <Ended call={call} another={another} onAnother={onAnother} />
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
            <p className="text-[0.8125rem] text-night-soft">{test.leaving}</p>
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

function Ended({
  call,
  another,
  onAnother,
}: Required<Pick<LiveCallProps, "call" | "another" | "onAnother">>) {
  // The server had opened the call, although nobody could talk yet.
  const mayHaveCost = call.id && (call.end === "not_connected" || call.end === "no_microphone");
  return (
    <>
      {mayHaveCost && <p>{test.reserved}</p>}
      <div className="flex flex-wrap justify-center gap-2.5">
        {call.id && (
          <Link className="button stage-start" href={href("/calls/:id", { id: call.id })}>
            {test.open}
          </Link>
        )}
        <Button
          className={call.id ? "button stage-other" : "button stage-start"}
          onClick={onAnother}
        >
          {another}
        </Button>
      </div>
    </>
  );
}

function Elapsed() {
  const [startedAt] = useState(Date.now);
  const [now, setNow] = useState(startedAt);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1_000);
    return () => clearInterval(timer);
  }, []);
  return (
    <span className="actions">
      <Tag tone="good" text={test.tags.connected} />
      <span>
        <span className="visually-hidden">{test.elapsed} </span>
        {formatPosition(now - startedAt)}
      </span>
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
