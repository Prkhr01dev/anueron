import { useQuery } from "@tanstack/react-query";
import { api, type Schemas } from "../../api/client.ts";
import { becameOf, useRequestsOf, type Became } from "../calls/became.ts";
import { CALLS_KEY } from "../calls/queries.ts";
import { REFRESH_MS } from "./queries.ts";
import { daysOfRound } from "./roundDays.ts";

type Person = Pick<Schemas["PersonInRun"], "call_id" | "state">;

interface CameOfPerson {
  call: Pick<Schemas["CallSummary"], "state" | "manager_answered">;
  became: Became;
}

/** The most that the server gives at once. */
const LIMIT = 100;

/**
 * What the calls of a round became. A person in a round has only the ID of a call, so the calls of
 * its days are asked for. For a call that is not among them, nothing but its state is known.
 */
export function useBecame(run: Schemas["RunSummary"], people: readonly Person[]) {
  const { first, last } = daysOfRound(run);
  const query = { playbook: run.playbook_id, from: first, to: last, limit: LIMIT };
  const { data, isPending } = useQuery({
    queryKey: [...CALLS_KEY, "of-round", query],
    queryFn: ({ signal }) => api("get", "/api/v1/calls", { query, signal }),
    refetchInterval: run.state === "live" ? REFRESH_MS : false,
  });
  const ids = new Set(people.map(({ call_id }) => call_id));
  const calls = data?.items.filter(({ id }) => ids.has(id)) ?? [];
  const requests = useRequestsOf(calls);
  return ({ call_id, state }: Person): CameOfPerson | null => {
    if (!call_id || !state) return null;
    const call = calls.find(({ id }) => id === call_id);
    if (call) return { call, became: becameOf(call, requests) };
    return {
      call: { state, manager_answered: null },
      became: { kind: isPending ? "loading" : "unknown" },
    };
  };
}
