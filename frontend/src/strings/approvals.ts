import type { Schemas } from "../api/client.ts";

const statuses: Record<Schemas["ProposalStatus"], string> = {
  needs_review: "Needs review",
  ready: "Ready to approve",
  approved: "Approved",
  declined: "Declined",
};

function requests(count: number): string {
  return count === 1 ? "1 request" : `${count} requests`;
}

export const approvals = {
  title: "Approvals",
  intro: "Nothing changes until you approve it.",
  statusFilter: "Status",
  statuses,
  empty: "Nothing is waiting. New requests appear here after a call.",
  emptyFiltered: "No requests match this.",
  nothingChosen: "Choose a request from the list to see its evidence.",
  tabs: { waiting: "Waiting", approved: "Approved", declined: "Declined", all: "All" },
  search: "Search by contact",
  canApprove: "Can it be approved?",
  selectAll: "Select all shown requests that you can decide",
  review: "Review",
  allRequests: "All requests",
  next: "Next request",
  titleOf: (action: string, contact: string) => `${action}: ${contact}`,
  unknownContact: "Unknown contact",

  details: {
    open: "What will be saved",
    approved: "What was saved",
    declined: "What was not saved",
  },
  openCall: "Open the call",
  versionShown: (version: number) => `Version ${version}`,
  versionLabel: "Version",
  stale:
    "There is a newer version. It may include your own last attempt. Load it and check it before you go on. That replaces what you typed here.",
  loadCurrent: "Load the current version",
  decided: { approved: "Approved.", declined: "Declined." },
  needsReview:
    "Some details need review. Edit them to fix or remove what is unclear, then approve.",
  ownerOnly: "Only an owner can approve or decline this.",

  effect: "If you approve",
  noEffect: "This action does not report any quantity it would change.",
  effectUnknown: "The effect can be shown once every detail is complete.",
  change: (before: number, after: number, unit: string) => `${before} to ${after} ${unit}`,

  values: "What was said on the call",

  history: "Edit history",
  edited: (from: number, to: number) => `Version ${from} to ${to}`,
  by: (person: string, time: string) => `By ${person}, ${time}`,
  before: "Before",
  after: "After",

  decision: "Decision",
  decidedBy: "By",
  decidedAt: "Time",
  reason: "Reason",

  bulk: {
    titles: {
      approved: "Approve the selected requests",
      declined: "Decline the selected requests",
    },
    checks: {
      approved: "Check what will be saved. This cannot be undone here.",
      declined: "Nothing will be saved for these requests.",
    },
    confirm: {
      approved: (count: number) => `Approve ${count}`,
      declined: (count: number) => `Decline ${count}`,
    },
    done: {
      approved: (count: number) => `${requests(count)} approved.`,
      declined: (count: number) => `${requests(count)} declined.`,
    },
    results: "What happened to each request:",
    staysWaiting: "Left out",
    leftOut: {
      needs_review: "It needs review. Open it to fix the details.",
      approved: "It was already approved.",
      declined: "It was already declined.",
    },
    reasonHint: "Kept with each decision, so others know why.",
    states: {
      sending: "Sending",
      done: "Done",
      refused: "Not done",
      unknown: "Not known",
      not_sent: "Not sent",
    },
  },

  approve: "Approve",
  approveTitle: (action: string) => `Approve: ${action}`,
  approveCheck: "Check what will be saved. This cannot be undone here.",
  confirmApprove: "Yes, approve",
  edit: "Edit",
  editTitle: (action: string) => `Edit: ${action}`,
  editIntro: "Saving creates a new version. It does not approve anything.",
  save: "Save changes",
  decline: "Decline",
  declineTitle: (action: string) => `Decline: ${action}`,
  declineHint: "Kept with the decision, so others know why.",
};
