import type { Schemas } from "../api/client.ts";
import { formatCount } from "../format.ts";

const statuses: Record<Schemas["ProposalStatus"], string> = {
  needs_review: "Needs review",
  ready: "Ready to approve",
  approved: "Approved",
  declined: "Declined",
};

function requests(count: number): string {
  return count === 1 ? "1 request" : `${count} requests`;
}

/** What an action does, in the words of the person who approves it. */
interface ActionWords {
  /** For the last question before it happens. */
  ask: string;
  steps: readonly string[];
}

const actions: Record<string, ActionWords> = {
  create_order: {
    ask: "Create this order?",
    steps: ["The order is created", "The stock of each item goes down"],
  },
  adjust_stock: {
    ask: "Change the stock like this?",
    steps: ["The stock of each item changes"],
  },
  log_feedback: {
    ask: "Save this as feedback?",
    steps: ["The comment is saved with the call"],
  },
  request_callback: {
    ask: "Save this call back?",
    steps: ["The day is noted for your team", "Nobody is called by itself"],
  },
};

export const approvals = {
  title: "Approvals",
  statuses,
  views: "Views",
  viewNames: {
    waiting: "Waiting",
    ready: "Ready",
    needs_review: "Needs review",
    decided: "Decided, 7 days",
  },
  decidedDays: "Decided",
  shownStatus: "Status",
  shownStatuses: { approved: "Approved", declined: "Declined", all: "All" },
  empty: {
    title: "Nothing waits for you",
    text: "When a caller orders something, the request appears here with the caller's own words. Nothing happens until you approve it.",
    playbooks: "See the playbooks",
  },
  noneInView: "No requests here.",
  messages: "Messages",
  messageProblem: "May not have arrived",
  beforeApproval: "Before approval",
  changed: "Changed by a person",
  emptyFiltered: "No requests match this.",
  nothingChosen: "Choose a request from the list.",
  list: "Requests",
  request: "The request",
  oneRequest: "Request",
  context: "About this request",
  search: "Search by contact, item or comment",
  allPlaybooks: "All playbooks",
  selectAll: "Select all shown requests that you can decide",
  review: "Review",
  allRequests: "All requests",
  next: "Next request",
  today: "Today",
  yesterday: "Yesterday",
  notComplete: (action: string) => `${action}, details unclear`,
  orderUnclear: "Order, details unclear",
  callBackOn: (day: string) => `Call back on ${day}`,

  sentence: {
    asksFor: " asks for ",
    reportsChange: " reports a stock change: ",
    of: " of ",
    and: " and ",
    by: (day: string) => ` by ${day}`,
    items: (count: number) => `${count} items`,
    unclearAmount: "an unclear amount",
    unclearItem: "an unclear item",
    nothingSold: "something that is not in your products",
    said: " said: ",
    callBack: " wants a call back on ",
    other: (action: string) => `${action}, for `,
  },

  call: (length: string) => `Call, ${length}`,
  openCall: "Open the call",
  versionShown: (version: number) => `Version ${version}`,
  versionLabel: "Version",
  stale:
    "There is a newer version. It may include your own last attempt. Load it and check it before you go on. That replaces what you typed here.",
  loadCurrent: "Load the current version",
  decidedToast: (decision: string, who: string) => `${decision}: ${who}`,
  saved: "Changes saved. Nothing is approved yet.",
  needsReview: "Listen, then set what is unclear. It cannot be approved before.",
  maybeOld: "This may be old. It can be approved once it has loaded again.",
  setFirst: "Set what is unclear first.",
  ownerOnly: "Only an owner can approve or decline this.",
  noWords: "No words for this line.",
  noQuote: "The words for this could not be found in the call.",

  /** Too little stock for what was asked. */
  short: {
    one: ({ asked, inStock }: { asked: number; inStock: number }) =>
      `${formatCount(asked)} asked, ${formatCount(inStock)} in stock`,
    several: (count: number) => `${count} products are short`,
    blocked: (what: string) => `${what}. It cannot be approved like this.`,
    product: (name: string, what: string) => `${name}: ${what}.`,
    addStock: "Add stock",
  },

  lines: {
    caption: "What was asked for",
    amount: { quantity: "Quantity", change: "Change" },
    item: "Item",
    ifApproved: "If you approve",
    stock: "Stock now",
    status: "Status",
    inStock: (count: string) => `${count} in stock`,
    short: (inStock: string, missing: string) => `${inStock} in stock, ${missing} short`,
    from: (before: string) => `${before} to `,
    setByPerson: (before: string) => `Set by a person, was ${before}`,
    added: "Added by a person",
    unclear: "unclear",
    unknown: "Unknown item",
    amountOf: (item: string) => `Amount of ${item}`,
    itemOf: (number: number) => `Item ${number}`,
    choose: "Choose an item",
    playProof: (what: string) => `${what}, play the words behind it`,
    remove: (item: string) => `Remove ${item}`,
    add: "Add an item",
  },
  problems: {
    noProduct: "Choose an item.",
    twice: "This item is on another line already.",
    quantity: "Enter a whole number from 1 to 10,00,000.",
    change: "Enter a whole number, such as 5 or -5. Not 0.",
    fix: "Correct the marked lines first.",
    none: "Keep at least one line. Decline the request if nothing should be saved.",
  },

  exchange: {
    around: "Around the quote",
    whole: "The whole call",
    showWhole: (count: number) => `Whole call, ${count} lines`,
    showLess: "Show less",
    empty: "There is no transcript of this call.",
  },
  notSold: "Asked for, but not in your products",
  alsoSaid: "Also from this call",
  details: "What will be saved",

  effect: "If you approve",
  done: "What was done",
  notDone: "Nothing was done, because it was declined.",
  actions,
  otherStep: (action: string) => `${action} is saved`,
  message: (people: string, isPreview: boolean) =>
    isPreview
      ? `WhatsApp message to the ${people}, shown here only: WhatsApp is not connected`
      : `WhatsApp message to the ${people}`,
  noMessage: (person: string, reason: string | undefined) =>
    `No message to the ${person}. ${reason ?? ""}`.trim(),
  earlier: "Earlier orders",
  noEarlier: "None.",
  newestShown: (count: number) => `Only the ${count} newest are here.`,
  allOrders: "See all orders",
  contact: "Contact",
  notSaved: "This number is not in your contacts.",
  contactFacts: { name: "Name", phone: "Phone", aiCalls: "AI calls" },
  phoneEnds: (last: string) => `ends in ${last}`,
  aiCalls: { agreed: "Agreed", none: "No consent saved", stopped: "Do not contact" },

  history: "Edit history",
  edited: (from: number, to: number) => `Version ${from} to ${to}`,
  by: (person: string, time: string) => `By ${person}, ${time}`,
  before: "Before",
  after: "After",

  decision: "Decision",
  decidedBy: "By",
  decidedAt: "Time",
  reason: "Reason",
  settled: (decision: string, person: string) => `${decision} by ${person}`,
  cannotUndo: "It cannot be undone here.",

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
    others: {
      refused: (count: number) => `${count} not done.`,
      unknown: (count: number) => `${count} not known, so check before you try again.`,
      not_sent: (count: number) => `${count} not sent.`,
    },
    results: "What happened to each request:",
    staysWaiting: "Left out",
    stockAfter: "Stock after this",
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
  approveOther: (action: string) => `Approve: ${action}?`,
  stockGoes: (item: string, before: string, after: string) =>
    `${item} goes from ${before} to ${after}.`,
  stockOfMany: (count: number) => `The stock of ${count} items changes.`,
  confirmApprove: "Yes, approve",
  edit: "Edit",
  changeAmount: "Change the amount",
  fix: "Set what is unclear",
  address: {
    title: "Where it goes",
    label: "Address",
    hint: "Leave it empty if they collect it.",
    unclear: "They named a place, but not clearly. Listen, then set it.",
    refused: "They did not give an address.",
    byPerson: "Set by a person",
  },
  editIntro: "Your change is saved with your name. What the caller said is kept.",
  save: "Save changes",
  decline: "Decline",
  declineReason: "Why do you decline it?",
  declineHint: "Why? Kept in the history",
  keys: { move: "next, previous", listen: "listen" },
};
