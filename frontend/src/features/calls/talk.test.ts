import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { registerHooks } from "node:module";
import { beforeEach, test } from "node:test";
import { setImmediate as soon } from "node:timers/promises";
import type { Agent, Caption, SarvamSdk } from "./talk.ts";

/*
 * The real SDK, against a made-up server, microphone and browser. No sound, no network, no cost.
 * Vite resolves these two kinds of addresses in the app, and Node needs telling.
 */
registerHooks({
  resolve(specifier, context, next) {
    if (specifier.endsWith("?url")) {
      return { url: "data:text/javascript,export default '/capture.js'", shortCircuit: true };
    }
    if (!context.parentURL?.includes("/voice-agents-sdk/") || !specifier.startsWith(".")) {
      return next(specifier, context);
    }
    const isFile = existsSync(new URL(`${specifier}.js`, context.parentURL));
    return next(`${specifier}${isFile ? "" : "/index"}.js`, context);
  },
});
const { talk } = await import("./talk.ts");
const realSdk = await import("@sarvam/voice-agents-sdk/browser");

type Sent = Record<string, unknown>;
type Hear = (sound: Uint8Array) => void | Promise<void>;

/** What our own server would be at the other end of. */
class Socket extends EventTarget {
  static last: Socket | undefined;
  readyState = 1;
  readonly sent: Sent[] = [];
  readonly url: string;

  constructor(url: string) {
    super();
    this.url = url;
    Socket.last = this;
    queueMicrotask(() => this.dispatchEvent(new Event("open")));
  }

  send(message: string): void {
    this.sent.push(JSON.parse(message) as Sent);
  }

  says(type: string, fields: Sent = {}): void {
    const data = JSON.stringify({ type: `server.${type}`, origin: "server", ...fields });
    this.dispatchEvent(new MessageEvent("message", { data }));
  }

  close(code = 1000, reason = ""): void {
    this.readyState = 3;
    this.dispatchEvent(Object.assign(new Event("close"), { code, reason, wasClean: true }));
  }

  sounds(): Uint8Array[] {
    return this.sent
      .filter(({ type }) => type === "client.media.audio_chunk")
      .map(({ audio_base64 }) => new Uint8Array(Buffer.from(audio_base64 as string, "base64")));
  }
}

/** Stands for the real microphone. */
class Microphone {
  static isOn = false;
  static hear: Hear = () => undefined;

  start(hear: Hear): Promise<void> {
    Microphone.isOn = true;
    Microphone.hear = hear;
    return Promise.resolve();
  }

  stop(): Promise<void> {
    Microphone.isOn = false;
    return Promise.resolve();
  }
}

const sdk = { ...realSdk, BrowserAudioInterface: Microphone } as unknown as SarvamSdk;
const BASE = "https://anueron.test/api/v1/browser-calls/1/";
const VOICE = new Uint8Array([1, 2, 3, 4]);
let requests: { url: string; key: string | null }[] = [];

beforeEach((context) => {
  requests = [];
  Socket.last = undefined;
  Microphone.isOn = false;
  // It reports each step there.
  if ("mock" in context) {
    context.mock.method(console, "log", () => undefined);
    context.mock.method(console, "warn", () => undefined);
  }
});

Object.assign(globalThis, {
  window: { WebSocket: Socket },
  fetch: (url: string, options: RequestInit) => {
    requests.push({ url, key: new Headers(options.headers).get("X-API-Key") });
    const signed = { url: "wss://anueron.test/ws?ticket=made-up", reference_id: "reference" };
    return Promise.resolve(Response.json(signed));
  },
});
// The SDK never clears one of its timers, which would keep the test from ending.
const { setInterval: every } = globalThis;
Object.assign(globalThis, {
  setInterval: (work: () => void, wait: number) => every(work, wait).unref(),
});

/** From the button until both sides are connected. */
async function connected() {
  const hangUp = new AbortController();
  const captions: Caption[] = [];
  const agents: Agent[] = [];
  const ended = talk(sdk, {
    baseUrl: BASE,
    signal: hangUp.signal,
    onConnected: (each) => agents.push(each),
    onCaption: (caption) => captions.push(caption),
  });
  while (!Microphone.isOn) await soon();
  const socket = Socket.last;
  assert.ok(socket);
  assert.equal(agents.length, 0);
  socket.says("action.interaction_connected", { interaction_id: "made-up" });
  await soon();
  const [agent] = agents;
  assert.ok(agent);
  return { agent, captions, ended, hangUp, socket };
}

test("a call goes through our own server, and the browser has no key to send", async () => {
  const { ended, hangUp, socket } = await connected();
  assert.equal(requests.length, 1);
  const [request] = requests;
  assert.ok(request);
  assert.ok(request.url.startsWith(BASE));
  assert.equal(request.key, "");
  assert.ok(socket.url.startsWith("wss://anueron.test/ws?ticket=made-up"));
  hangUp.abort();
  await ended;
});

test("what both sides say is shown while they talk", async () => {
  const { captions, ended, hangUp, socket } = await connected();
  socket.says("event.transcription", { role: "bot", content: "नमस्ते" });
  socket.says("event.transcription", { role: "user", content: "दस पैकेट" });
  await soon();
  assert.deepEqual(captions, [
    { isAgent: true, text: "नमस्ते" },
    { isAgent: false, text: "दस पैकेट" },
  ]);
  hangUp.abort();
  await ended;
});

test("nothing that is said while muted leaves the browser", async () => {
  const { agent, ended, hangUp, socket } = await connected();
  await Microphone.hear(VOICE);
  assert.deepEqual(socket.sounds(), [VOICE]);
  agent.mute();
  await Microphone.hear(VOICE);
  // The SDK sends silence instead, so that the agent knows we are still there.
  while (socket.sounds().length < 2) await new Promise((resolve) => setTimeout(resolve, 5));
  assert.ok(
    socket
      .sounds()
      .slice(1)
      .every((sound) => sound.every((each) => each === 0)),
  );
  agent.unmute();
  await Microphone.hear(VOICE);
  assert.deepEqual(socket.sounds().at(-1), VOICE);
  hangUp.abort();
  await ended;
});

test("hanging up closes the line and the microphone", async () => {
  const { ended, hangUp, socket } = await connected();
  hangUp.abort();
  assert.equal(await ended, "completed");
  assert.equal(socket.readyState, 3);
  assert.equal(Microphone.isOn, false);
});

test("a call that our server ends says why, and lets go of the microphone", async () => {
  const { ended, socket } = await connected();
  socket.close(1000, "time_limit");
  assert.equal(await ended, "time_limit");
  assert.equal(Microphone.isOn, false);
});

test("a call that was given up before it began reaches nobody", async () => {
  const options = {
    baseUrl: BASE,
    onConnected: () => assert.fail(),
    onCaption: () => assert.fail(),
  };
  const reason = await talk(sdk, { ...options, signal: AbortSignal.abort() });
  assert.equal(reason, "not_connected");
  assert.equal(requests.length, 0);
});
