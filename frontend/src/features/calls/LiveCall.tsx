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
    <div className="two-columns">
      <Section
        title={test.call}
        headingId={CALL_ID}
        aside={isConnected ? <Elapsed /> : <Tag text={test.tags[phase]} />}
      >
        <div className="live-call">
          <CallMark isOn={isConnected} />
          <p className="call-phase">{progress}</p>
          {isConnected && <p role="status">{isMuted ? test.muted : test.unmuted}</p>}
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
              <p className="muted small">{test.leaving}</p>
            </>
          )}
        </div>
      </Section>
      <Section title={test.captions}>
        <Captions captions={captions} />
        <p className="muted small">{test.captionsHint}</p>
      </Section>
    </div>
  );
}

/** Shows only that a call is on. It does not follow the sound. */
function CallMark({ isOn }: { isOn: boolean }) {
  return (
    <svg className={isOn ? "call-mark on" : "call-mark"} viewBox="0 0 120 64" aria-hidden="true">
      <path d="M8 26v12M21 20v24M34 12v40M47 4v56M60 16v32M73 4v56M86 12v40M99 20v24M112 26v12" />
    </svg>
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
      <div className="actions">
        {call.id && (
          <Link className="button dark" href={href("/calls/:id", { id: call.id })}>
            {test.open}
          </Link>
        )}
        <Button onClick={onAnother}>{another}</Button>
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
