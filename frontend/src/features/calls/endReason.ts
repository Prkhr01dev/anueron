import type { strings } from "../../strings/index.ts";

export type EndReason = keyof typeof strings.calls.test.ends;

/** The words the server closes a call with. Without one of them, the connection was cut. */
const FROM_SERVER: readonly EndReason[] = [
  "completed",
  "no_credits",
  "not_allowed",
  "time_limit",
  "unavailable",
];

export function endReasonFrom(closeReason: unknown, wasConnected: boolean): EndReason {
  const reason = FROM_SERVER.find((reason) => reason === closeReason) ?? "lost";
  // The server has one word for a service that never answered and one that stopped answering.
  return reason === "unavailable" && wasConnected ? "dropped" : reason;
}

/** Why the browser did not open the microphone, from the name of its own error. */
export function microphoneProblem(cause: unknown): EndReason {
  const name = cause instanceof Error ? cause.name : "";
  if (name === "NotFoundError") return "microphone_missing";
  return name === "NotReadableError" ? "microphone_busy" : "no_microphone";
}
