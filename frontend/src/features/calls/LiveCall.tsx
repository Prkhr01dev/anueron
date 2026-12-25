import { useEffect, useRef, useState } from "react";
import { announce } from "../../app/announce.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { Section } from "../../components/Section.tsx";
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
  onAnother: () => void;
}

export function LiveCall({ call, onEnd, onMute, onAnother }: LiveCallProps) {
  const { phase, isMuted, captions, end } = call;
  const isConnected = phase === "connected";
  const progress = end ? test.ends[end] : test.phases[phase];
  // The button that was pressed has gone in these two.
  const focusOn = phase === "asking" || phase === "ended" ? CALL_ID : undefined;
  useEffect(() => announce(progress, focusOn), [progress, focusOn]);
  return (
    <>
      <Section title={test.call} headingId={CALL_ID}>
        <div className="split">
          <p className="call-phase">{progress}</p>
          {isConnected && <Elapsed />}
        </div>
        {isConnected && <p role="status">{isMuted ? test.muted : test.unmuted}</p>}
        {phase === "ended" ? (
          <Ended call={call} onAnother={onAnother} />
        ) : (
          <>
            <div className="actions">
              <Button look="dark" isBusy={phase === "ending"} onClick={onEnd}>
                {test.end}
              </Button>
              {isConnected && (
                <Button onClick={() => onMute(!isMuted)}>
                  {isMuted ? test.unmute : test.mute}
                </Button>
              )}
            </div>
            <p className="muted">{test.leaving}</p>
          </>
        )}
      </Section>
      <Section title={test.captions}>
        <p className="muted">{test.captionsHint}</p>
        <Captions captions={captions} />
      </Section>
    </>
  );
}

function Ended({ call, onAnother }: { call: TestCall; onAnother: () => void }) {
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
        <Button onClick={onAnother}>{test.another}</Button>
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
    <p className="speech-time">
      {test.elapsed} {formatPosition(now - startedAt)}
    </p>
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
            <li key={index}>
              <Speech isAgent={isAgent} speaker={isAgent ? test.agent : test.you} text={text} />
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
