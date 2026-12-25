import { useState, type Ref } from "react";
import { pauseOthers } from "../../audio.ts";
import { Notice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";

const { calls } = strings;

export function Recording({ ref, callId }: { ref: Ref<HTMLAudioElement>; callId: string }) {
  const [hasFailed, setHasFailed] = useState(false);
  return (
    <>
      <audio
        ref={ref}
        controls
        preload="metadata"
        aria-label={calls.recording}
        src={`/api/v1/calls/${encodeURIComponent(callId)}/recording`}
        onPlay={(event) => pauseOthers(event.currentTarget)}
        onError={() => setHasFailed(true)}
      />
      {hasFailed && <Notice tone="danger">{calls.recordingFailed}</Notice>}
    </>
  );
}
