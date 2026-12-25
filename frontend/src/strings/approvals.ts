import type { Schemas } from "../api/client.ts";

const statuses: Record<Schemas["ProposalStatus"], string> = {
  needs_review: "Needs review",
  ready: "Waiting for approval",
  approved: "Approved",
  declined: "Declined",
};

export const approvals = {
  title: "Approvals",
  intro: "Prepared from calls. Nothing changes until a person approves it.",
  statusFilter: "Status",
  statuses,
  empty: "No proposals yet. They appear here after a call has been processed.",
  emptyFiltered: "No proposals with this status.",
  unknownContact: "Unknown contact",

  details: "Details",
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
