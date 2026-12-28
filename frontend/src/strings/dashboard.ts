import type { Schemas } from "../api/client.ts";
import type { Preset } from "../components/period.ts";
import { clock } from "../format.ts";
import { common } from "./common.ts";
import { counted, unitOf } from "./counted.ts";

const presets: Record<Preset, string> = {
  today: "Today",
  "7d": "7 days",
  "30d": "30 days",
  month: "This month",
};

const statuses: Record<Schemas["SummaryStatus"], string> = {
  so_far: "This day is not final yet.",
  final: "This day is final.",
};

/** As the lists write the day, but inside a sentence. */
function since(day: string | null): string {
  if (day === null) return "";
  return `, the first since ${day === common.today || day === common.yesterday ? day.toLowerCase() : day}`;
}

export const dashboard = {
  title: "Dashboard",
  period: "Days",
  presets,
  allPlaybooks: "All playbooks",
  /** After the days, on the button of a phone. */
  everyPlaybook: "all playbooks",
  onePlaybook: "one playbook",
  allDirections: "In and out",
  directions: { inbound: "Incoming", outbound: "Outgoing" } satisfies Record<
    Schemas["CallSummary"]["direction"],
    string
  >,

  failed: (part: string) => `${part} could not be loaded.`,
  failedNote: "The other parts of this page are not affected.",
  stale: "This could not be brought up to date, so it may be old.",
  showAll: (count: number) => `Show all ${count}`,
  showFewer: "Show fewer",

  strip: {
    title: "In short",
    calls: "Calls",
    ways: (incoming: number, outgoing: number) =>
      [incoming > 0 && `${incoming} in`, outgoing > 0 && `${outgoing} out`]
        .filter(Boolean)
        .join(", "),
    talk: "Conversation",
    minutes: (minutes: number) => (minutes === 0 ? "Under 1 min" : `${minutes} min`),
    usual: (length: string) => `Usually ${length}`,
    waiting: "Waiting for you",
    ofRequests: (count: number) => `of ${counted(count, "request", "requests")}`,
    allDecided: "All decided",
    orders: "Orders approved",
    declined: (count: number) => `${count} declined`,
  },

  latest: {
    title: "Latest calls",
    all: (count: number) => (count === 1 ? "Open in Calls" : `All ${count} calls`),
  },

  needs: {
    title: "What needs you now",
    requests: "Requests that wait",
    waiting: (count: number, first: string | null) =>
      `${count} ${count === 1 ? "request waits" : "requests wait"}${since(first)}`,
    newest: (shown: number, count: number) => `The newest ${shown} of ${count}`,
    openApprovals: "Open approvals",
    none: "Nothing needs you now",
    items: {
      requests: (count: number) => (count === 1 ? "request waits" : "requests wait"),
      late_orders: (count: number) => (count === 1 ? "order is late" : "orders are late"),
      orders_due_today: (count: number) =>
        count === 1 ? "order is due today" : "orders are due today",
      value_calls: (count: number) =>
        count === 1 ? "call with a value to check" : "calls with a value to check",
      unread_calls: (count: number) =>
        count === 1 ? "call could not be read" : "calls could not be read",
      message_problems: (count: number) =>
        count === 1 ? "request with a message problem" : "requests with a message problem",
      empty_products: (count: number) =>
        count === 1 ? "product out of stock" : "products out of stock",
      running_out: (count: number) =>
        count === 1 ? "product runs out soon" : "products run out soon",
      unknown_calls: (count: number) =>
        count === 1 ? "call with an unknown result" : "calls with an unknown result",
    },
  },

  went: {
    title: "How did it go?",
    none: (days: number) => `No calls ${days === 1 ? "on this day" : `in these ${days} days`}.`,
    noneNext: "Choose other days, or remove a filter.",
    compared: (calls: number, before: Before, days: string) => {
      const more = calls - before.calls;
      const word = more > 0 ? "more" : "fewer";
      const than =
        more === 0
          ? `As many calls as ${days}`
          : `${counted(Math.abs(more), `${word} call`, `${word} calls`)} than ${days}`;
      const were = before.completed === 1 ? "was" : "were";
      return `${than}, when ${before.completed} of ${before.calls} ${were} completed and ${counted(before.orders, "order was", "orders were")} approved.`;
    },
    /** How the server's sentence writes its figures. */
    figures: {
      calls: (count: number) => counted(count, "call", "calls"),
      completed: (count: number) => `${count} completed`,
      orders: (count: number) => counted(count, "order", "orders"),
      waiting: (count: number) => counted(count, "request", "requests"),
    },
    stillToday: "Today is not over yet.",
    path: "From call to order",
    pathNote: "Calls at each step",
    reached: "Got this far",
    stillWaits: "Still waits for you",
    steps: {
      calls: "Calls",
      completed: "Completed",
      with_request: "With a request",
      with_approved_request: "Approved",
      with_order: "Became orders",
    },
    /** What became of the calls that did not reach a step. */
    rest: {
      completed: (gone: number) => `${gone} not completed`,
      with_request: (gone: number) => counted(gone, "call without one", "calls without one"),
      with_order: (gone: number) => `${gone} for something else`,
      waiting: (count: number) => `${count} ${count === 1 ? "waits" : "wait"}`,
      declined: (count: number) => `${count} declined`,
    },
    byDay: "Calls each day",
    byWeek: "Calls each week",
    before: "All calls, period before",
    outcomes: {
      completed: "Completed",
      ended_early: "Ended early",
      not_reached: "Not reached",
      processing: "Still processing",
    },
  },

  day: {
    statuses,
    changed: (time: string) => `Last change: ${time}.`,
    connected: (count: number) => counted(count, "call", "calls"),
    connectedEnd: "connected.",
    problems: "What still needs a look from this day",
    noProblems: "Nothing from this day needs a look",
    message: (name: string) => `Message: ${name}`,
    callAt: (time: string) => `Call at ${time}`,
    checkIn: (time: string) => `Value to check in the call at ${time}`,
    notProcessed: "Could not be read",
    paused: "Paused",
  },

  when: {
    title: "When people call",
    zone: "India time",
    onlyOutgoing: "Incoming calls fill this picture, and there were none here.",
    each: (count: number) =>
      `${counted(count, "incoming call, at its time. Press it", "incoming calls, each at its time. Press one")} to open it.`,
    eachDay: (count: number) =>
      `${counted(count, "incoming call, at its time", "incoming calls, each at its time")}. Press a day to open its calls.`,
    busiest: (hours: number[]) =>
      `Busiest from ${hours.map((hour) => `${clock(hour)} to ${clock(hour + 1)}`).join(" and ")}`,
    noBusiest: "No hour stands out",
    share: (calls: number, hours: number) => `${calls}${hours > 1 ? " in each" : ""} of`,
    incoming: (count: number) => counted(count, "incoming call", "incoming calls"),
    single: (times: string[], calls: number) =>
      times.length === 1
        ? `The busiest single hour was ${times.join("")}, with ${counted(calls, "call", "calls")}.`
        : `The busiest single hours were ${times.join(" and ")}, with ${counted(calls, "call", "calls")} each.`,
    at: (day: string, hour: number) => `${day} at ${clock(hour)}`,
    gridLabel: "Incoming calls by weekday and hour, India time",
    day: "Day",
    hour: clock,
    cell: (day: string, hour: number, calls: number) =>
      `${day}, ${clock(hour)}: ${counted(calls, "call", "calls")}`,
  },

  wants: {
    title: "What do they want?",
    note: "In approved orders",
    openStock: "Open stock",
    noProducts: "Approved orders fill this list.",
    ordered: "ordered",
    orderedIn: (quantity: number, unit: string) => `${unitOf(quantity, unit)} ordered`,
    noneLeft: "None left",
    left: lasts,
    stockLeft: (available: number, unit: string, days: number | null) =>
      `${available} ${unitOf(available, unit)} left${days === null ? "" : `, ${lasts(days)}`}`,
    asked: (count: number) =>
      count === 1 ? "1 question was asked" : `${count} questions were asked`,
    noAnswer: "No answer is verified yet",
    answers: (count: number) => `${counted(count, "verified answer", "verified answers")}, below`,
    listen: "Listen",
    findings: "What people answered",
    answersOf: (playbook: string, count: number) =>
      `${playbook}, ${counted(count, "verified answer", "verified answers")}`,
    average: "on average",
    excluded: (count: number) =>
      `${counted(count, "call", "calls")} left out, because no answer was verified`,
    more: (count: number) => counted(count, "more answer", "more answers"),
    counted: "Calls behind this",
    calls: (count: number) => counted(count, "call", "calls"),
    call: (number: number) => `Call ${number}`,
    inCall: "Show in the call",
  },

  people: {
    title: "Who should I talk to?",
    openContacts: "Open contacts",
    wantedManager: "Asked for the manager, nobody answered",
    firstCall: "Called for the first time",
    nobody: "Nobody waits for a call from you.",
    quiet: "Gone quiet",
    quietNote: "nothing for longer than usual",
    gap: (usual: number, now: number) =>
      `usually every ${usual === 1 ? "day" : `${usual} days`}, now ${now}`,
    ordersBefore: (count: number) => counted(count, "order before", "orders before"),
    notCallable: "No consent",
    choose: (name: string) => `Choose ${name}`,
    chooseFirst: "Choose who to call",
    plan: (count: number) => `Plan calls to ${counted(count, "person", "people")}`,
    shown: (shown: number, all: number) => `The first ${shown} of ${all}.`,
    best: "Most orders",
    orders: (count: number) => counted(count, "order", "orders"),
    newCallers: (count: number) => counted(count, "first time caller", "first time callers"),
    optOuts: (count: number) => `${counted(count, "person", "people")} asked not to be contacted`,
    unfiltered:
      "Gone quiet, first calls and opt-outs count everything, whatever playbook or direction is chosen.",
  },

  trust: {
    title: "Can I trust it?",
    none: "After the first completed call, this shows what was checked against the recording.",
    values: {
      verified: "verified in the recording",
      needs_review: "to listen to",
      not_stated: "not said in the call",
      refused: "not answered on purpose",
    } satisfies Record<Schemas["ValueStatus"], string>,
    listen: "Listen to them",
    decided: (approved: number, declined: number) =>
      [approved > 0 && `${approved} approved`, declined > 0 && `${declined} declined`]
        .filter(Boolean)
        .join(", "),
    asHeard: (count: number) =>
      count === 1
        ? "Approved as heard"
        : `${count === 2 ? "Both" : `All ${count}`} approved as heard`,
    changed: (changed: number, approved: number) =>
      `${changed} of ${approved} changed before approval`,
    spent: "Spent",
    costs: (cap: string) => `Spent. Calls stop at ${cap}`,
    used: (spent: string, cap: string) => `${spent} of ${cap}`,
    costParts: (calls: string, models: string) =>
      `On these days: ${calls} for calls, ${models} for models.`,
  },

  /** For a business without any call. */
  starter: {
    sentence: "No calls yet. Your dashboard starts with the first one.",
    parts: [
      {
        title: "How did it go?",
        icon: "chart",
        text: "Each day’s calls, and how many became orders.",
        start: { action: "Make a test call", href: "/calls/new", isOwners: false },
      },
      {
        title: "When do people call?",
        icon: "clock",
        text: "When your calls come in.",
        start: null,
      },
      {
        title: "What do they want?",
        icon: "products",
        text: "The products they order, and how long your stock lasts.",
        start: { action: "Add products", href: "/products/import", isOwners: true },
      },
      {
        title: "Who should I talk to?",
        icon: "contacts",
        text: "Your best customers, and those who went quiet.",
        start: { action: "Add contacts", href: "/contacts/import", isOwners: true },
      },
      {
        title: "Can I trust it?",
        icon: "verified",
        text: "How many values were checked against the recording, and what was changed before approval.",
        start: null,
      },
    ] as const,
  },
};

interface Before {
  calls: number;
  completed: number;
  orders: number;
}

function lasts(days: number): string {
  return days === 0 ? "less than a day" : `about ${counted(days, "day", "days")}`;
}
