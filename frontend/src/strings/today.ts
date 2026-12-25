import type { Schemas } from "../api/client.ts";

const statuses: Record<Schemas["SummaryStatus"], string> = { so_far: "So far", final: "Final" };

function answers(count: number): string {
  return count === 1 ? "1 answer" : `${count} answers`;
}

function theCalls(count: number): string {
  return count === 1 ? "the call" : "the calls";
}

export const today = {
  title: "Today",
  day: "Day",
  dayHint: "The day in India on which a call started.",
  statuses,
  shown: (day: string) => `Results for ${day}`,
  changed: (time: string) => `Last change: ${time}`,

  calls: "Calls",
  callsHint:
    "Completed, ended early, not reached and still processing add up to the attempted calls.",

  findings: "Findings",
  noFindings: "No number or choice question was answered in these calls.",
  answers,
  answerCalls: (count: number) => `${answers(count)}: show ${theCalls(count)}`,
  excluded: (count: number) =>
    `${count} left out, because no answer was verified: show ${theCalls(count)}`,
  call: (number: number) => `Call ${number}`,
  average: "Average",
  tooFew: "Fewer than five answers, so each one is shown on its own.",
  noVerified: "No verified answers.",
  newest: "Newest answers",

  waiting: "Waiting for a decision",
  nothingWaiting: "Nothing is waiting.",
  proposals: "Proposals",
  values: "Details to check in the call",
  failedCalls: "Calls that could not be processed",
  notProcessed: "Processing failed",
  callAt: (time: string) => `Call at ${time}`,
  messages: "Messages that may not have arrived",
};
