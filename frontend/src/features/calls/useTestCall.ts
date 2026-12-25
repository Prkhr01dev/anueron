import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { moveFocus } from "../../app/announce.ts";
import type { EndReason } from "./endReason.ts";
import { CALLS_KEY } from "./queries.ts";
import { loadSdk, mayUseMicrophone, talk, type Agent, type Caption } from "./talk.ts";

/** The headings that take the focus when a call starts or ends, and before the next one. */
export const CALL_ID = "test-call";
export const SETUP_ID = "test-setup";

export type Phase = "asking" | "connecting" | "connected" | "ending" | "ended";

export interface TestCall {
  phase: Phase;
  /** Known once the server has opened the call. */
  id: string | null;
  captions: Caption[];
  isMuted: boolean;
  end: EndReason | null;
}

const NEW_CALL: TestCall = { phase: "asking", id: null, captions: [], isMuted: false, end: null };

/**
 * One test call at a time, started and ended only by a person. Nothing here tries again:
 * each attempt can cost money.
 */
export function useTestCall() {
  const client = useQueryClient();
  const [call, setCall] = useState<TestCall | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const hangUp = useRef<AbortController | null>(null);
  const agent = useRef<Agent | null>(null);
  const opening = useMutation({
    mutationFn: (body: Schemas["NewBrowserCall"]) => api("post", "/api/v1/browser-calls", { body }),
  });

  useEffect(() => () => hangUp.current?.abort(), []);

  function update(change: Partial<TestCall>): void {
    setCall((current) => current && { ...current, ...change });
  }

  async function converse(chosen: Schemas["NewBrowserCall"], signal: AbortSignal) {
    if (!(await mayUseMicrophone(signal))) return "no_microphone";
    const sdk = await loadSdk();
    if (signal.aborted) return "not_connected";
    update({ phase: "connecting" });
    const { id, base_url } = await opening.mutateAsync(chosen);
    update({ id });
    return talk(sdk, {
      baseUrl: base_url,
      signal,
      onConnected: (connected) => {
        agent.current = connected;
        update({ phase: "connected" });
      },
      onCaption: (caption) =>
        setCall((current) => current && { ...current, captions: [...current.captions, caption] }),
    });
  }

  async function start(chosen: Schemas["NewBrowserCall"]): Promise<void> {
    if (hangUp.current) return;
    const controller = new AbortController();
    hangUp.current = controller;
    setError(null);
    setCall(NEW_CALL);
    try {
      update({ phase: "ended", end: await converse(chosen, controller.signal) });
    } catch (cause) {
      setError(cause as Error);
      reset();
    } finally {
      hangUp.current = null;
      agent.current = null;
      void client.invalidateQueries({ queryKey: CALLS_KEY });
    }
  }

  function end(): void {
    update({ phase: "ending" });
    hangUp.current?.abort();
  }

  function setMuted(isMuted: boolean): void {
    if (isMuted) agent.current?.mute();
    else agent.current?.unmute();
    update({ isMuted });
  }

  /** Back to the choice of a playbook. */
  function reset(): void {
    setCall(null);
    moveFocus(SETUP_ID);
  }

  return { call, error, start, end, setMuted, reset };
}
