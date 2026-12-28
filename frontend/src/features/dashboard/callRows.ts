import type { Schemas } from "../../api/client.ts";
import { formatTime, todayInIndia } from "../../format.ts";
import { dayName } from "../approvals/days.ts";
import { isOpen } from "../approvals/queries.ts";
import { timeOf } from "../calls/callState.ts";

/** Below this the calls are listed one by one: so few make no pattern to draw. */
export const FEWEST_FOR_CHARTS = 10;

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

export function becameOf({ id, state }: Pick<Call, "id" | "state">, requests: Requests): Became {
  const own = (requests ?? []).filter(({ call_id }) => call_id === id);
  // The one that waits for a person comes first.
  const request = own.find(isOpen) ?? own[0];
  if (request) return { kind: "request", request, more: own.length - 1 };
  if (!OVER.has(state)) return { kind: "not_yet" };
  if (requests === undefined) return { kind: "loading" };
  return { kind: requests === null ? "unknown" : "none" };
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
