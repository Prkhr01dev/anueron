import type { Schemas } from "../../api/client.ts";
import { formatDuration } from "../../format.ts";

type Call = Schemas["CallDetail"];
type Progress = Pick<Call, "state" | "failed_job">;

const LIVE = ["queued", "dialing", "in_progress"];

/** Not over yet, so its cost is still the reserved maximum. */
export function isLive(state: Call["state"]): boolean {
  return LIVE.includes(state);
}

/** Will change by itself soon. A failed job stops that, although the state stays "processing". */
export function isSettling({ state, failed_job }: Progress): boolean {
  return isLive(state) || (state === "processing" && !failed_job);
}

/**
 * The transcript is there, but its details are still being taken out or checked. Every call that
 * has been read has values, even if they only say that nothing was stated.
 */
export function isBeingRead({
  state,
  failed_job,
  values,
}: Progress & { values: Pick<Call["values"][number], "review_reason">[] }): boolean {
  const isUnfinished =
    values.length === 0 || values.some((value) => value.review_reason === "not_checked");
  return state === "completed" && !failed_job && isUnfinished;
}

/** 1 min 05 s, or null before a call has ended and when nobody was reached. */
export function lengthOf({
  state,
  started_at,
  ended_at,
}: Pick<Call, "state" | "started_at" | "ended_at">): string | null {
  if (state === "not_reached" || !started_at || !ended_at) return null;
  return formatDuration(Date.parse(ended_at) - Date.parse(started_at));
}

export function timeOf({
  started_at,
  created_at,
}: Pick<Schemas["CallSummary"], "started_at" | "created_at">): string {
  return started_at ?? created_at;
}
