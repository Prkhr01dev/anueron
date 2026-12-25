import { useEffect, useRef, useState } from "react";
import { api, urlOf } from "../../api/client.ts";
import { ApiError } from "../../api/errors.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { pauseOthers } from "../../audio.ts";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";

const { evidence } = strings;
const CLIP = "/api/v1/values/{value_id}/clip";

interface PlayClipProps {
  valueId: string;
  /** What the clip proves, for people who hear the button and not its surroundings. */
  name: string;
}

/** Plays only the seconds in which this value was said. Nothing is loaded before that. */
export function PlayClip({ valueId, name }: PlayClipProps) {
  const audio = useRef<HTMLAudioElement>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const path = { value_id: valueId };
  const { submit, isBusy, error } = useSubmit({
    send: async () => {
      if (audio.current && !(await hasStarted(audio.current))) throw await reasonFor(path);
    },
  });

  // Without this, a clip would go on after its page has closed.
  useEffect(() => {
    const player = audio.current;
    return () => player?.pause();
  }, []);

  function stop(): void {
    if (!audio.current) return;
    audio.current.pause();
    audio.current.currentTime = 0;
  }

  const ready = isPlaying ? evidence.stopClip : evidence.playClip;
  const label = isBusy ? evidence.loadingClip : ready;
  return (
    <div className="clip">
      <Button
        aria-label={`${label}: ${name}`}
        isBusy={isBusy}
        onClick={isPlaying ? stop : () => submit()}
      >
        <Icon name={isPlaying ? "stop" : "play"} />
        {label}
      </Button>
      <audio
        ref={audio}
        preload="none"
        src={urlOf(CLIP, { path })}
        onPlay={(event) => pauseOthers(event.currentTarget)}
        onPlaying={() => setIsPlaying(true)}
        onPause={() => setIsPlaying(false)}
        onEnded={() => setIsPlaying(false)}
        onError={() => setIsPlaying(false)}
      />
      <ErrorNotice error={error} />
    </div>
  );
}

/** False when the clip could not be loaded or played. */
async function hasStarted(audio: HTMLAudioElement): Promise<boolean> {
  // A player that failed once stays failed until it loads again.
  if (audio.error) audio.load();
  audio.currentTime = 0;
  try {
    await audio.play();
    return true;
  } catch (cause) {
    // Stopped before it began, because another one was started or the page was left.
    return cause instanceof DOMException && cause.name === "AbortError";
  }
}

/** A player never says why it failed, so this asks the server. */
async function reasonFor(path: { value_id: string }): Promise<Error> {
  try {
    await api("get", CLIP, { path });
  } catch (cause) {
    if (cause instanceof ApiError && cause.status === 404) {
      return new ApiError(cause.code, cause.status, evidence.noClip);
    }
    if (cause instanceof ApiError && cause.status !== 200) return cause;
  }
  // The server has the clip, but this browser could not play it.
  return new ApiError("not_played", 0, evidence.clipFailed);
}
