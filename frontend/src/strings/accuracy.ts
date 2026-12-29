import { formatDate } from "../format.ts";
import { counted } from "./counted.ts";

export const accuracy = {
  title: "Accuracy",
  link: "How accurate is Anueron?",
  sentence: "What we measured, and what went wrong",
  intro:
    "People we know play shopkeepers and customers from cards with known facts. The figures show how well Anueron works. They are the same for every business, and say nothing about your own calls or real demand.",
  notMeasured: "Not measured yet",
  unreadable: "Cannot be read",
  noCalls: "The test calls have not been measured yet. Only the assistant has.",
  results: {
    title: "Results and targets",
    metric: "What is measured",
    result: "Result",
    target: "Target",
    met: "Target met",
    missed: "Target missed",
    reason: (reason: string) => `Why: ${reason}.`,
  },
  broken: "The results of the test calls are saved, but cannot be read. They are not shown here.",
  calls: {
    count: (made: number, planned: number) => `${made} of ${planned} planned test calls made`,
    version: (commit: string, isChanged: boolean) =>
      `Program version ${commit.slice(0, 7)}${isChanged ? ", with changes that were not saved" : ""}`,
    models: (names: readonly string[]) => `Models: ${names.join(", ")}`,
    changedCards: (cards: readonly string[]) =>
      `Cards changed after they were fixed: ${cards.join(", ")}`,
  },
  errors: {
    title: "Mistakes in the test calls",
    none: "No mistakes were found.",
  },
  playbook: (name: string) => `Test calls: ${name}`,
  assistant: {
    title: "Questions to the assistant",
    right: (right: number, total: number) => `${right} of ${total} right`,
    round: (number: number) => `Round ${number}`,
    asked: (day: string, model: string) => `Asked on ${formatDate(day)}, model ${model}`,
    mistakes: (count: number) => counted(count, "wrong reply", "wrong replies"),
    wanted: "Expected",
    reply: "Reply",
    noReply: "No reply",
    none: "Every reply was right.",
    caution:
      "With 20 questions, one more or less may be chance. All of them were written inside the project.",
  },
  practice: {
    title: "Used while building",
    note: "These figures prove nothing",
    text: "Anueron was improved with these calls and questions, so good results here are no evidence.",
    calls: "Tuning calls",
    count: (made: number, listed: number) => `${made} of ${listed} made`,
    language:
      "In round 1 nobody checked the language of a reply. Since round 2, a reply in the wrong language counts as wrong.",
  },
};
