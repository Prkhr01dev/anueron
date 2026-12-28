import type { Schemas } from "../api/client.ts";
import { formatAmount, formatShortDay } from "../format.ts";

const stages: Record<Schemas["OrderStage"], string> = {
  to_prepare: "To prepare",
  ready: "Ready",
  handed_over: "Handed over",
};

/** A quantity and its unit stay on one line. */
const NO_BREAK = "\u00a0";

export const orders = {
  title: "Orders",
  views: {
    to_prepare: stages.to_prepare,
    ready: stages.ready,
    late: "Late",
    today: "Due today",
    handed_over: stages.handed_over,
    all: "All orders",
  },
  empty: {
    to_prepare: "Nothing to prepare",
    ready: "Nothing to hand over",
    late: "No order is late",
    today: "No order is due today",
    handed_over: "Nothing handed over yet",
    all: "No orders yet",
  },
  emptyHint: "An order appears here when you approve a request from a call.",
  noMatch: "No orders match",
  show: "Show",
  search: "Contact or product",
  day: "Approved on",
  approvedOn: (day: string) => `Approved ${/^\d/.test(day) ? day : day.toLowerCase()}`,
  order: "Order",
  contact: "Contact",
  lines: "Items",
  oneContact: "One person",
  quantity: formatAmount,
  item: (name: string, count: number, unit: string) =>
    `${formatAmount(count, unit).replaceAll(" ", NO_BREAK)} of ${name}`,
  more: (count: number) => (count === 1 ? "1 more item" : `${count} more items`),
  noMessage: "No message",
  messages: "WhatsApp",
  view: "View order",
  approval: "Open the request",
  call: "Open the call",

  stage: "Progress",
  stages,
  areLate: (count: number) => (count === 1 ? "1 order is late." : `${count} orders are late.`),
  showLate: "Show them",
  groups: {
    late: "Late",
    today: "Today",
    tomorrow: "Tomorrow",
    unclear: "Day unclear",
    none: "No day given",
  },
  /** On the button that says so. */
  mark: {
    to_prepare: "Mark as to prepare",
    ready: "Mark as ready",
    handed_over: "Mark as handed over",
  } satisfies Record<Schemas["OrderStage"], string>,
  back: (stage: string) => `Back to “${stage}”`,
  moved: (who: string, stage: string) => `${stage}: ${who}`,
  next: {
    to_prepare: "Next: pack it, then mark it as ready.",
    ready: "Next: hand it over, then say so here.",
    handed_over: "Nothing is left to do.",
  } satisfies Record<Schemas["OrderStage"], string>,
  onlyNoted: "This only keeps track. It changes no stock and sends no message.",
  changedMeanwhile:
    "Somebody else changed this order a moment ago. This is how it is now. Nothing of yours was saved.",
  approved: "Approved",
  by: (who: string, when: string) => `${who}, ${when}`,
  notYet: "Not yet",
  skipped: "Not noted",
  history: (count: number) => `All ${count} steps, with corrections`,

  needed: "Needed",
  due: {
    late: (day: string) => `Late, was due ${day}`,
    today: "Due today",
    tomorrow: "Due tomorrow",
    yesterday: "yesterday",
    on: (day: string) => `Due ${formatShortDay(day)}`,
    was: (day: string) => `Was due ${formatShortDay(day)}`,
    unclear: "Day unclear",
    none: "No day given",
  },
  sentence: {
    ordered: " ordered ",
    items: (count: number) => `${count} items`,
    and: " and ",
    by: (day: string) => `, needed by ${formatShortDay(day)}`,
  },

  ordered: "What was ordered",
  neededBy: "Needed by",
  address: "Deliver to",
  noAddress: "No address was given.",
  addressByPerson: "Set by a person. The call has other words.",
  sameWords: (day: string) => `The day, ${formatShortDay(day)}, is in the same words.`,
  dayUnclear: "A day was named, but not clearly. Listen, and ask the contact if you need to.",
  wordsGone: "The words behind this order were deleted, or a person added it.",
  quantityHead: "Quantity",
  told: "Who was told",
  related: "Where it came from",
  toApproval: "The request",
  toCall: "The call",
  toContact: "The contact",
  toOrders: "All their orders",
};
