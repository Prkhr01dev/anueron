import type { strings } from "../../strings/index.ts";

export type EndReason = keyof typeof strings.calls.test.ends;

/** The words the server closes a call with. Without one of them, the connection was cut. */
const FROM_SERVER: readonly EndReason[] = ["completed", "not_allowed", "time_limit", "unavailable"];

export function endReasonFrom(closeReason: unknown): EndReason {
  return FROM_SERVER.find((reason) => reason === closeReason) ?? "lost";
}
