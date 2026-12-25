import { api, urlOf } from "../../api/client.ts";
import { ApiError } from "../../api/errors.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { usePlayback } from "../../components/usePlayback.ts";
import { strings } from "../../strings/index.ts";

const { evidence } = strings;
const CLIP = "/api/v1/values/{value_id}/clip";

/** Plays only the seconds in which this value was said. Nothing is loaded before that. */
export function useClip(valueId: string) {
  const { audio, events, seek, ...playback } = usePlayback();
  const path = { value_id: valueId };
  const { submit, isBusy, error } = useSubmit({
    send: async () => {
      if (audio.current && !(await hasStarted(audio.current))) throw await reasonFor(path);
    },
  });

  function toggle(): void {
    if (!playback.isPlaying || !audio.current) {
      submit();
      return;
    }
    audio.current.pause();
    seek(0);
  }

  const ready = playback.isPlaying ? evidence.stopClip : evidence.playClip;
  return {
    ...playback,
    label: isBusy ? evidence.loadingClip : ready,
    isBusy,
    error,
    toggle,
    sound: { ref: audio, preload: "none", src: urlOf(CLIP, { path }), ...events },
  } as const;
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
