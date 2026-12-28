import type { Schemas } from "../api/client.ts";

/** Keeps a number on the line of what it counts. */
const NBSP = "\u00a0";

const LANDING = "https://anueron.amplify.app/";

export const demo = {
  tab: "Demo · Anueron",
  landing: LANDING,
  about: "About Anueron",
  title: "Hear what was said. See what waits for a person.",
  intro:
    "An AI agent held these phone calls. Every answer keeps the words behind it, and a person decides what happens next.",
  whoPlayed:
    "People we know played the callers and agreed to share this. You can look and listen, but change nothing.",

  calls: "Shared calls",
  older: "Show older calls",
  heading: (day: string, outcome: string) => `${day}, ${outcome.toLowerCase()}`,

  verified: (verified: number, all: number) => {
    if (all === 0) return "Nothing was captured from this call.";
    if (all === 1) return verified ? `1${NBSP}detail verified.` : `1${NBSP}detail, not verified.`;
    return verified === all
      ? `All ${all}${NBSP}details verified.`
      : `${verified} of ${all}${NBSP}details verified.`;
  },
  waiting: (count: number) =>
    count === 1
      ? `1${NBSP}request waits for a person.`
      : `${count}${NBSP}requests wait for a person.`,
  allDecided: (decision: "approved" | "declined", count: number) =>
    count === 1 ? `A person ${decision} the request.` : `A person ${decision} every request.`,
  mixed: "A person decided on every request.",
  noRequest: "It led to no request.",

  amountUnclear: "Amount not clear",
  itemUnclear: "item not clear",
  notStated: "Nobody said this, so it stays empty.",
  refused: "They did not want to say.",
  unclear: "This was not clear.",
  silent: "The sound of this part is not shared.",

  decision: "The decision",
  decisions: {
    needs_review:
      "A person has to clear up what is unclear first. Nothing is saved until they approve it.",
    ready: "Nothing is saved until a person approves it.",
    approved: "A person approved it. Only then was it saved.",
    declined: "A person declined it, so nothing was saved.",
  } satisfies Record<Schemas["ProposalStatus"], string>,
  inTheApp: "In the app, a manager approves, edits or declines here.",
  nothingToDecide: "This call asked for nothing that needs a decision.",

  empty: { title: "No calls are shared yet", text: "When a call is shared, you can hear it here." },
  closed: {
    title: "The demo is not open right now",
    text: "You can still read what Anueron does.",
  },
  private: {
    title: "This demo opens with a private link",
    text: "Ask the person who shared it with you.",
  },
  notShared: {
    title: "This call is not shared",
    text: "It may have been taken back. Choose another one.",
  },
  busy: "Many people are looking from your network. Wait a minute, then try again.",
  clipsBusy: "Many clips were played from your network. Wait a minute, then play it again.",

  /** For the owner, on the page of a call. */
  sharing: {
    title: "Public demo",
    onlyTeam: "Only your team can see this call.",
    share: "Share in the public demo",
    shared: "Shared",
    whatIsShared:
      "Anyone with the private link of the demo can see the answers and hear the clips. Names and phone numbers are not shown.",
    notShown: "This call is marked as shared, but the demo does not show it now.",
    open: "Open the demo",
    stop: "Stop sharing",
    whyNot: {
      erased: "What was said in this call was deleted, so there is nothing to share.",
      no_contact:
        "This call has no contact, so nobody’s agreement can be saved. It cannot be shared.",
      not_finished: "A call can be shared once it has ended and has been read.",
      may_name_an_address: "An address may have been said in this call, so it stays private.",
    } satisfies Record<Exclude<Schemas["CannotShare"], "no_demo">, string>,
    ask: "Share this call in the demo?",
    whoSees:
      "Anyone with the private link will see the answers and the words behind them, and hear those parts of the call. They do not see the contact’s name or number.",
    agreement: "Their agreement",
    agreementText: "Agreeing to the call is not enough. They must have agreed to a public demo.",
    agreedOn: "When they agreed",
    method: "How they agreed",
    methodHint: "For example: they said yes in a message",
    listened: "I listened to the whole call, and nobody is named in it.",
    confirm: "Share this call",
    done: "Shared in the public demo.",
    stopped: "Not shared any more.",
  },
};
