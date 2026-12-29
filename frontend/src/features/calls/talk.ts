import type {
  AsyncAudioInterface,
  BrowserAudioInterface,
  ConversationAgent,
} from "@sarvam/voice-agents-sdk/browser";
import { ApiError } from "../../api/errors.ts";
import { strings } from "../../strings/index.ts";
import captureUrl from "./capture.worklet.js?url";
import { endReasonFrom, microphoneProblem, type EndReason } from "./endReason.ts";
import { Speaker } from "./playback.ts";

const SAMPLE_RATE = 16_000;

export interface Caption {
  isAgent: boolean;
  text: string;
}

export type Agent = Pick<ConversationAgent, "mute" | "unmute">;

interface TalkOptions {
  /** From `POST /browser-calls`: our own proxy, which holds the key. */
  baseUrl: string;
  /** Hangs up, or keeps the call from connecting at all. */
  signal: AbortSignal;
  onConnected: (agent: Agent) => void;
  onCaption: (caption: Caption) => void;
}

export type SarvamSdk = typeof import("@sarvam/voice-agents-sdk/browser");

export function loadSdk(): Promise<SarvamSdk> {
  return import("@sarvam/voice-agents-sdk/browser").catch(() => {
    throw new ApiError("not_loaded", 0, strings.calls.test.notLoaded);
  });
}

/** Asks for permission and lets go at once. The SDK opens the microphone again when it connects. */
async function openMicrophoneOnce(): Promise<void> {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  for (const track of stream.getTracks()) track.stop();
}

/** Why it cannot be used, or null when it can. Hanging up does not wait for the question. */
export async function askForMicrophone(signal: AbortSignal): Promise<EndReason | null> {
  const { promise: hungUp, resolve: hangUp } = Promise.withResolvers<null>();
  signal.addEventListener("abort", () => hangUp(null), { once: true });
  const problem = openMicrophoneOnce().then(() => null, microphoneProblem);
  return Promise.race([problem, hungUp]);
}

/** Holds one conversation, and lets go of the microphone and the connection however it ends. */
export async function talk(sdk: SarvamSdk, options: TalkOptions): Promise<EndReason> {
  const { baseUrl, signal, onConnected, onCaption } = options;
  if (signal.aborted) return "not_connected";
  let wasConnected = false;
  const { promise: ended, resolve: end } = Promise.withResolvers<EndReason>();
  const speaker = new Speaker();
  /** The call is over at Sarvam, but its last words may still be playing. */
  const endAfterLastWords = (reason: EndReason) => {
    void speaker.finished().then(() => end(reason));
  };
  const agent = new sdk.ConversationAgent({
    apiKey: "", // The key stays on our server (SECURITY S6).
    platform: "browser",
    baseUrl,
    audioInterface: sound(sdk, speaker, () => end("no_microphone")),
    config: {
      interaction_type: sdk.InteractionType.CALL,
      input_sample_rate: SAMPLE_RATE,
      output_sample_rate: SAMPLE_RATE,
      // The SDK insists on these. Our server ignores them and uses its own.
      user_identifier_type: "custom",
      user_identifier: "tester",
      org_id: "-",
      workspace_id: "-",
      app_id: "-",
    },
    stateCallback: (state) => {
      if (state !== sdk.AgentState.CONNECTED) return;
      wasConnected = true;
      onConnected(agent);
    },
    transcriptCallback: ({ role, content }) => {
      onCaption({ isAgent: (role as string) === "bot", text: content });
      return Promise.resolve();
    },
    endCallback: () => {
      endAfterLastWords("completed");
      return Promise.resolve();
    },
    // The SDK reports a lost or closed connection nowhere else.
    telemetryCallback: ({ name, properties }) => {
      if (name === "ws_disconnected") {
        const reason = "reason" in properties ? properties.reason : undefined;
        endAfterLastWords(endReasonFrom(reason, wasConnected));
      }
    },
  });
  const hangUp = () => end(wasConnected ? "completed" : "not_connected");
  signal.addEventListener("abort", hangUp, { once: true });
  try {
    await agent.start();
    return await ended;
  } catch {
    return "unavailable";
  } finally {
    await agent.stop();
  }
}

function sound(sdk: SarvamSdk, speaker: Speaker, onFailure: () => void): AsyncAudioInterface {
  const audio = new sdk.BrowserAudioInterface();
  loadWorkletFromOurServer(audio);
  let isStopped = false;
  /**
   * The SDK hangs up only after this, so a failure here would leave a paid call running. It turns
   * the microphone off first, and what can fail after that is closing a player twice.
   */
  const release = async () => {
    await Promise.allSettled([audio.stop(), speaker.close()]);
  };
  return {
    // The SDK swallows a failure here, and a stop during the start would leave the microphone on.
    start: async (send) => {
      try {
        await audio.start(send);
      } catch {
        if (!isStopped) {
          // Ends the call, and with it everything that was opened here.
          onFailure();
          return;
        }
      }
      if (isStopped) await release();
    },
    stop: () => {
      isStopped = true;
      return release();
    },
    output: (piece, sampleRate) => speaker.play(piece, sampleRate ?? SAMPLE_RATE),
    interrupt: () => speaker.interrupt(),
  };
}

/** The SDK would load this code from a `blob:` address, which our CSP blocks. */
function loadWorkletFromOurServer(audio: BrowserAudioInterface): void {
  Object.defineProperty(audio, "loadWorklet", {
    value: (context: AudioContext) => context.audioWorklet.addModule(captureUrl),
  });
}
