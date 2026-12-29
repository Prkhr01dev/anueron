import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { moveFocus } from "../../app/announce.ts";
import { planQuery } from "../plan/queries.ts";
import type { PlanAfter } from "./afterCall.ts";
import type { EndReason } from "./endReason.ts";
import { CALLS_KEY } from "./queries.ts";
import { askForMicrophone, loadSdk, talk, type Agent, type Caption } from "./talk.ts";

/** The headings that take the focus when a call starts or ends, and before the next one. */
export const CALL_ID = "test-call";
export const SETUP_ID = "test-setup";

export type Phase = "asking" | "connecting" | "connected" | "ending" | "ended";

export interface TestCall {
  phase: Phase;
  /** Known once the server has opened the call. */
  id: string | null;
  /** By this browser's clock. */
  connectedAt: number | null;
  captions: Caption[];
  isMuted: boolean;
  end: EndReason | null;
  /** Asked for once the call is over: only the server knows whether a free call is left. */
  planAfter: PlanAfter;
}

const NEW_CALL: TestCall = {
  phase: "asking",
  id: null,
  connectedAt: null,
  captions: [],
  isMuted: false,
  end: null,
  planAfter: undefined,
};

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
    const problem = await askForMicrophone(signal);
    if (problem) return problem;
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
        update({ phase: "connected", connectedAt: Date.now() });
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
      update({ planAfter: await reloadPlan() });
    }
  }

  async function reloadPlan(): Promise<PlanAfter> {
    // An answer that was asked for before the end would come too early.
    await client.cancelQueries({ queryKey: planQuery.queryKey });
    return client.query({ ...planQuery, staleTime: 0 }).catch(() => null);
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
