import { api, urlOf } from "../../api/client.ts";
import { ApiError } from "../../api/errors.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { usePlayback } from "../../components/usePlayback.ts";
import { strings } from "../../strings/index.ts";
import { clipProblem } from "../demo/problem.ts";

const { evidence } = strings;
const CLIP = "/api/v1/values/{value_id}/clip";
const DEMO_CLIP = "/api/v1/demo/values/{value_id}/clip";
const OPT_OUT_CLIP = "/api/v1/calls/{call_id}/opt-out/clip";

export type Clip = ReturnType<typeof useClip>;

/** Plays only the seconds in which this value was said. */
export function useClip(valueId: string) {
  const path = { value_id: valueId };
  return useSound(urlOf(CLIP, { path }), () => api("get", CLIP, { path }));
}

/** Plays only the seconds in which somebody asked for no more calls. */
export function useOptOutClip(callId: string): Clip {
  const path = { call_id: callId };
  return useSound(urlOf(OPT_OUT_CLIP, { path }), () => api("get", OPT_OUT_CLIP, { path }));
}

/** The same for a visitor of the demo, whom the server knows by the demo's own cookie. */
export function useDemoClip(valueId: string): Clip {
  const path = { value_id: valueId };
  return useSound(urlOf(DEMO_CLIP, { path }), () =>
    api("get", DEMO_CLIP, { path }).catch((cause: unknown) => {
      throw clipProblem(cause);
    }),
  );
}

/** Nothing is loaded before it is played. `ask` gets the same clip, to learn why it failed. */
function useSound(src: string, ask: () => Promise<unknown>) {
  const { audio, events, seek, ...playback } = usePlayback();
  const { submit, isBusy, error } = useSubmit({
    send: async () => {
      if (audio.current && !(await hasStarted(audio.current))) throw await reasonFor(ask);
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
    sound: { ref: audio, preload: "none", src, ...events },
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
async function reasonFor(ask: () => Promise<unknown>): Promise<Error> {
  try {
    await ask();
  } catch (cause) {
    if (cause instanceof ApiError && cause.status === 404) {
      return new ApiError(cause.code, cause.status, evidence.noClip);
    }
    if (cause instanceof ApiError && cause.status !== 200) return cause;
  }
  // The server has the clip, but this browser could not play it.
  return new ApiError("not_played", 0, evidence.clipFailed);
}
