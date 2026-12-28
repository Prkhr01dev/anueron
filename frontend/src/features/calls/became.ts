import { useQuery } from "@tanstack/react-query";
import { api, type Schemas } from "../../api/client.ts";
import { dayName } from "../../components/period.ts";
import { formatTime, todayInIndia } from "../../format.ts";
import { isOpen, PROPOSALS_KEY } from "../approvals/queries.ts";
import { timeOf } from "./callState.ts";

type Call = Schemas["CallSummary"];
type Request = Schemas["ProposalSummary"];

/** What a call became. "unknown" is never shown as if there were no request. */
export type Became =
  | { kind: "loading" | "unknown" | "not_yet" | "none" }
  | { kind: "request"; request: Request; more: number };

/** The requests of the same days. Undefined while they load, null when not all of them are known. */
export type Requests = readonly Request[] | null | undefined;

/** Only these are over, so that a request would be there by now. */
const OVER: ReadonlySet<Call["state"]> = new Set(["completed", "ended_early"]);

/** A completed call is still read for a while. Before that, "no request" could turn out wrong. */
const READING_MS = 10 * 60_000;

export function becameOf(
  { id, state, ended_at }: Pick<Call, "id" | "state" | "ended_at">,
  requests: Requests,
  now = Date.now(),
): Became {
  const own = (requests ?? []).filter(({ call_id }) => call_id === id);
  // The one that waits for a person comes first.
  const request = own.find(isOpen) ?? own[0];
  if (request) return { kind: "request", request, more: own.length - 1 };
  if (!OVER.has(state)) return { kind: "not_yet" };
  if (requests === undefined) return { kind: "loading" };
  const isFresh = ended_at !== null && now - Date.parse(ended_at) < READING_MS;
  return { kind: requests === null || isFresh ? "unknown" : "none" };
}

export function newestFirst<Row extends Pick<Call, "started_at" | "created_at">>(
  calls: readonly Row[],
): Row[] {
  return calls.toSorted((one, other) => Date.parse(timeOf(other)) - Date.parse(timeOf(one)));
}

/** "10:33 am", or with its day where more than one is shown. */
export function whenOf(
  call: Pick<Call, "started_at" | "created_at">,
  isOneDay: boolean,
  today = todayInIndia(),
): string {
  const time = timeOf(call);
  const day = dayName(todayInIndia(new Date(time)), today);
  return isOneDay ? formatTime(time) : `${day}, ${formatTime(time)}`;
}

/** The most that the server gives at once. */
const LIMIT = 100;

/**
 * What the calls on a page became, for `becameOf`. The requests are asked for by the days of these
 * calls. When there are more than one answer holds, or none comes, they are not known.
 */
export function useRequestsOf(
  calls: readonly Pick<Call, "started_at" | "created_at">[] | undefined,
): Requests {
  const days = (calls ?? []).map((call) => todayInIndia(new Date(timeOf(call)))).toSorted();
  const query = { from: days[0] ?? null, to: days.at(-1) ?? null, limit: LIMIT };
  const { data, isError } = useQuery({
    queryKey: [...PROPOSALS_KEY, "of-calls", query],
    queryFn: ({ signal }) => api("get", "/api/v1/proposals", { query, signal }),
    enabled: days.length > 0,
  });
  if (isError || data?.next_before) return null;
  return data?.items;
}
