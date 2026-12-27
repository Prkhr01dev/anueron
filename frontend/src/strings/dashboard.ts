import type { Schemas } from "../api/client.ts";
import type { Preset } from "../components/period.ts";
import { clock } from "../format.ts";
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

function earlier(days: number): string {
  return days === 1 ? "the day before" : `the ${days} days before`;
}

export const dashboard = {
  title: "Dashboard",
  period: "Days",
  presets,
  allPlaybooks: "All playbooks",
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

  needs: {
    title: "What needs you now",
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
    notes: {
      late_orders: "Not handed over yet",
      orders_due_today: "Not handed over yet",
      value_calls: "Listen to what was said",
      unread_calls: "Open to see why",
      message_problems: "Failed, or may not have arrived",
      empty_products: "None left",
      unknown_calls: "Not tried again",
    },
    since: (time: string) => `since ${time}`,
    runsOut: (name: string, days: number) => `${name}: ${lasts(days)} left`,
  },

  went: {
    title: "How did it go?",
    none: "No calls in this period, nor just before it. Choose other days, or remove a filter.",
    noCalls: "There is nothing to draw for this period.",
    compared: (calls: number, before: Before, days: string) => {
      if (before.calls === 0) return `There were no calls to compare with in ${days}.`;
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
    pathNote: "calls at each step",
    steps: {
      calls: "Calls",
      completed: "Completed",
      with_request: "With a request",
      with_approved_request: "Approved",
      with_order: "Became orders",
    },
    /** What became of the calls that did not reach a step, in two short lines. */
    rest: {
      completed: (gone: number): Lines => [`${gone} not`, "completed"],
      with_request: (gone: number): Lines => [`${gone} without`, "a request"],
      with_approved_request: (declined: number, waiting: number): Lines => [
        `${waiting} ${waiting === 1 ? "waits" : "wait"},`,
        `${declined} declined`,
      ],
      with_order: (gone: number): Lines => [`${gone} for`, "something else"],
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
    message: (name: string) => `Message: ${name}`,
    callAt: (time: string) => `Call at ${time}`,
    checkIn: (time: string) => `Value to check in the call at ${time}`,
    notProcessed: "Could not be read",
    paused: "Paused",
  },

  when: {
    title: "When do people call?",
    none: "No calls in this period.",
    onlyOutgoing: "Only incoming calls are shown here, and this choice has none.",
    tooFew: (count: number) =>
      `${counted(count, "incoming call", "incoming calls")} in this period. From 20 calls on, this shows the hours in which your phone is busiest.`,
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
    conversation: "Conversation",
    minutes: (minutes: number) => `${minutes} min`,
    usual: "Typical call",
    fewLengths: "Too few calls to say how long one usually takes.",
    noRecording: "No call in this period has a recording, so its length is not known.",
    note: (calls: number, before: number, days: number) =>
      `India time. ${counted(calls, "recorded call", "recorded calls")}. ${before} min in ${earlier(days)}.`,
  },

  wants: {
    title: "What do they want?",
    products: "Most ordered products",
    ordered: "Most ordered, approved",
    quantity: "Quantity",
    change: "Change",
    stock: "In stock",
    lasts: "Lasts, estimated",
    noProducts: "Approved orders fill this list, with how long your stock lasts at that pace.",
    unitOf,
    compared: (now: number, before: number) =>
      now === before ? "no change" : `${Math.abs(now - before)} ${now > before ? "more" : "fewer"}`,
    inStock: "in stock",
    noneLeft: "None left",
    left: lasts,
    noEstimate: "Too few days to say",
    otherUnit: "Counted in another unit",
    findings: "What people answered",
    noFindings: "Answers to your playbooks’ questions are counted here, from 5 answers on.",
    answersOf: (playbook: string, count: number) =>
      `${playbook}, ${counted(count, "verified answer", "verified answers")}`,
    average: "on average",
    tooFew: "Fewer than 5 answers, so each one stands on its own.",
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
    part: "People to talk to",
    quiet: "Gone quiet",
    quietNote: "ordered at least twice before, nothing for longer than usual",
    nobodyQuiet: "Nobody who usually orders has gone quiet.",
    gap: (usual: number, now: number) =>
      `usually every ${usual === 1 ? "day" : `${usual} days`}, now ${now}`,
    ordersBefore: (count: number) => counted(count, "order before", "orders before"),
    notCallable: "No consent",
    choose: (name: string) => `Choose ${name}`,
    chooseFirst: "Choose who to call",
    plan: (count: number) => `Plan calls to ${counted(count, "person", "people")}`,
    shown: (shown: number, all: number) => `The first ${shown} of ${all}.`,
    best: "Most orders",
    nobodyBest: "Contacts with approved orders appear here.",
    orders: (count: number) => counted(count, "order", "orders"),
    newCallers: (count: number) => counted(count, "person", "people"),
    newCallersEnd: (before: number, days: number) =>
      `called for the first time, ${before} in ${earlier(days)}.`,
    optOuts: (count: number) => counted(count, "person", "people"),
    optOutsEnd: (before: number, days: number) =>
      `asked not to be contacted, ${before} in ${earlier(days)}.`,
    unfiltered:
      "Gone quiet, first calls and opt-outs count everything, whatever playbook or direction is chosen.",
  },

  trust: {
    title: "Can I trust it, and what does it cost?",
    part: "Checks and costs",
    none: "After the first completed call, this shows how many values were checked against the recording.",
    values: (count: number) => `${counted(count, "value", "values")} heard`,
    statuses: {
      verified: "Verified in the recording",
      not_stated: "Not stated by the caller",
      needs_review: "Needs a person",
      refused: "Caller refused to say",
    } satisfies Record<Schemas["ValueStatus"], string>,
    verifiedBefore: (percent: number | null, days: number) =>
      percent === null
        ? `No values in ${earlier(days)}.`
        : `${percent}% were verified in ${earlier(days)}.`,
    decisions: "People decide",
    noneApproved: "No request from these calls was approved.",
    changed: (changed: number, approved: number) => `${changed} of ${approved}`,
    changedNote: (approved: number, field: string | null) =>
      `approved ${approved === 1 ? "request was" : "requests were"} changed by a person first${field ? `, most often “${field}”` : ""}.`,
    medianNote: (decided: number) =>
      `is the typical time from a request to your decision, from ${counted(decided, "decision", "decisions")}.`,
    fewDecisions: (decided: number) =>
      `${counted(decided, "decision", "decisions")} in this period. From 5 on, you see how long they take.`,
    medianBefore: (length: string, days: number) => `It was ${length} in ${earlier(days)}.`,
    minutes: (count: number) => `${count} min`,
    hours: (count: number) => counted(count, "hour", "hours"),
    days: (count: number) => counted(count, "day", "days"),
    costs: "Spent",
    costParts: (calls: string, models: string) => `${calls} for calls, ${models} for models.`,
    ofCap: (spent: string) =>
      `is your limit for all time. ${spent} of it is spent. Calls stop when it is reached. Only owners see this.`,
  },

  /** For a business without any call. */
  starter: {
    sentence: "No calls yet. Your dashboard starts with the first one.",
    parts: [
      {
        title: "How did it go?",
        text: "Each day’s calls, and how many became orders.",
        start: { action: "Make a test call", href: "/calls/new", isOwners: false },
      },
      {
        title: "When do people call?",
        text: "Your busiest hours, from 20 incoming calls on.",
        start: null,
      },
      {
        title: "What do they want?",
        text: "The products they order, and how long your stock lasts.",
        start: { action: "Add products", href: "/products/import", isOwners: true },
      },
      {
        title: "Who should I talk to?",
        text: "Your best customers, and those who went quiet.",
        start: { action: "Add contacts", href: "/contacts/import", isOwners: true },
      },
      {
        title: "Can I trust it?",
        text: "How many values were checked, and what the calls cost.",
        start: null,
      },
    ],
  },
};

type Lines = readonly [string, string];

interface Before {
  calls: number;
  completed: number;
  orders: number;
}

function lasts(days: number): string {
  return days === 0 ? "less than a day" : `about ${counted(days, "day", "days")}`;
}
