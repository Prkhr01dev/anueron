import type { Schemas } from "../api/client.ts";

const statuses: Record<Schemas["ValueStatus"], string> = {
  verified: "Verified",
  needs_review: "Needs review",
  not_stated: "Not stated",
  refused: "Refused",
};

const reviewReasons: Record<Schemas["ReviewReason"], string> = {
  not_checked: "This has not been checked yet.",
  unclear: "Part of the answer was not clear.",
  no_evidence: "We could not find where this was said.",
  quote_not_found: "The quoted words are not in the transcript.",
  contact_not_heard: "Only the agent said this. The contact's reply is missing.",
  not_heard: "The contact was not clearly heard saying this.",
  not_allowed: "This is outside what the playbook allows.",
  changed_later: "The contact seems to have changed this later in the call.",
  no_match: "This is not in the catalogue.",
  several_matches: "More than one item in the catalogue fits.",
  unit_unclear: "The unit was not said, or differs from the catalogue.",
  not_sure: "We are not sure this is what the contact meant.",
};

export const evidence = {
  title: "What was captured",
  statuses,
  reviewReasons,
  empty: "Nothing was captured from this call.",
  later: "Captured details appear here after the call has been processed.",
  item: {
    amount: (amount: string, item: string) => `${amount} of ${item}`,
    unclearAmount: (item: string) => `${item}, unclear amount`,
    /** At the start of the line, and inside it. */
    unclear: { first: "An unclear item", inside: "an unclear item" },
    heardAs: "heard as ",
    quoted: (words: string) => `“${words}”`,
  },
  valueNumber: (name: string, number: number) => `${name}, ${number}`,
  hearLine: "Show in the call",
  goToLine: "Go to the words",
  saidAt: (from: string, to: string) => `${from} to ${to}`,
  callLine: (length: string, turns: number) =>
    `The whole call, ${length}. The caller spoke ${turns === 1 ? "once" : `${turns} times`}.`,
  playClip: "Play the clip",
  stopClip: "Stop the clip",
  loadingClip: "Loading the clip",
  noClip:
    "There is no clip for this. Either the recording is not saved, or it is too short to cut a part from.",
  clipFailed: "The clip could not be played. Try again.",
};
