import type { Schemas } from "../api/client.ts";

const statuses: Record<Schemas["SummaryStatus"], string> = { so_far: "So far", final: "Final" };

const figures: Record<Schemas["CallOutcome"], string> = {
  attempted: "Calls",
  connected: "connected",
  completed: "Completed",
  ended_early: "Ended early",
  not_reached: "Not reached",
  processing: "still processing",
};

function answers(count: number): string {
  return count === 1 ? "1 answer" : `${count} answers`;
}

function theCalls(count: number): string {
  return count === 1 ? "the call" : "the calls";
}

export const today = {
  title: "Today",
  intro: "What your calls found, and what needs you.",
  allPlaybooks: "All",
  figures,
  statuses,
  changed: (time: string) => `Last change: ${time}`,

  calls: "Calls",

  findings: "What people said",
  noFindings: "No number or choice question was answered in these calls.",
  answers,
  answerCalls: (count: number) => `${answers(count)}: show ${theCalls(count)}`,
  excluded: (count: number) =>
    `${count} left out, because no answer was verified: show ${theCalls(count)}`,
  call: (number: number) => `Call ${number}`,
  average: "Average",
  tooFew: "Fewer than five answers, so each one is shown on its own.",
  noVerified: "No verified answers.",

  waiting: "Needs a decision",
  nothingWaiting: "No request from this day is waiting.",
  seeAll: (count: number) => `See all ${count}`,
  problems: "Also needs a look",
  showAll: (count: number) => `Show all ${count}`,
  showFewer: "Show fewer",
  message: (name: string) => `Message: ${name}`,
  checkIn: (time: string) => `Detail to check in the call at ${time}`,
  moreAnswers: (count: number) => `${count} more`,
  notProcessed: "Processing failed",
  callAt: (time: string) => `Call at ${time}`,
};
