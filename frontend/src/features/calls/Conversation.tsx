import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { useSearchParam } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Notice } from "../../components/Notice.tsx";
import { Player } from "../../components/Player.tsx";
import { Section } from "../../components/Section.tsx";
import { usePlayback } from "../../components/usePlayback.ts";
import { strings } from "../../strings/index.ts";
import { Transcript } from "./Transcript.tsx";

const { calls } = strings;

interface ConversationProps {
  call: Schemas["CallDetail"];
  isSettling: boolean;
}

/** The recording, and under it what was said, line by line. */
export function Conversation({ call, isSettling }: ConversationProps) {
  const { id, recording_ms, transcript } = call;
  const [linkedLine] = useSearchParam("line");
  const isOwner = useUser().role === "owner";
  const [hasFailed, setHasFailed] = useState(false);
  const { audio, events, seek, isPlaying, position } = usePlayback();
  const mayPlay = isOwner && recording_ms !== null;
  const missingRecording = isSettling ? calls.recordingLater : calls.noRecording;

  function play(): void {
    setHasFailed(false);
    // A player that failed once stays failed until it loads again.
    if (audio.current?.error) audio.current.load();
    // Whatever goes wrong here also reaches `onError`.
    audio.current?.play().catch(() => undefined);
  }

  return (
    <Section title={calls.transcript}>
      {mayPlay ? (
        <>
          <Player
            label={isPlaying ? calls.pauseRecording : calls.playRecording}
            isPlaying={isPlaying}
            stopIcon="pause"
            onToggle={() => (isPlaying ? audio.current?.pause() : play())}
            position={position}
            length={recording_ms}
            onSeek={seek}
          />
          <audio
            ref={audio}
            preload="none"
            src={`/api/v1/calls/${encodeURIComponent(id)}/recording`}
            {...events}
            onError={() => {
              events.onError();
              setHasFailed(true);
            }}
          />
          {hasFailed && <Notice tone="danger">{calls.recordingFailed}</Notice>}
        </>
      ) : (
        <p className="muted">{recording_ms === null ? missingRecording : calls.ownersListen}</p>
      )}
      {transcript.length > 0 ? (
        <Transcript
          lines={transcript}
          linkedLine={linkedLine}
          playingAt={isPlaying ? position : null}
          onPlay={
            mayPlay
              ? (ms) => {
                  seek(ms);
                  play();
                }
              : undefined
          }
        />
      ) : (
        <p className="muted">{isSettling ? calls.transcriptLater : calls.noTranscript}</p>
      )}
    </Section>
  );
}
