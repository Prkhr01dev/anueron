import type { Schemas } from "../../api/client.ts";
import { formatAmount, formatCount, formatDate } from "../../format.ts";
import { isDay, type Json } from "../../json.ts";
import { strings } from "../../strings/index.ts";

type Value = Schemas["DemoValue"];
type Line = Schemas["DemoLine"];

const { demo } = strings;

/** What a call came to, in two sentences. */
export function summaryOf({
  values,
  requests,
}: Pick<Schemas["DemoCallDetail"], "values" | "requests">): string {
  const verified = values.filter(({ status }) => status === "verified").length;
  return `${demo.verified(verified, values.length)} ${resultOf(requests)}`;
}

function resultOf(requests: readonly Schemas["DemoRequest"][]): string {
  const count = requests.length;
  if (count === 0) return demo.noRequest;
  const open = requests.filter(({ status }) => status === "ready" || status === "needs_review");
  if (open.length > 0) return demo.waiting(open.length);
  if (requests.every(({ status }) => status === "approved")) {
    return demo.allDecided("approved", count);
  }
  if (requests.every(({ status }) => status === "declined")) {
    return demo.allDecided("declined", count);
  }
  return demo.mixed;
}

export interface Question {
  /** Of its first value, for a key: two questions can have the same words. */
  id: string;
  question: string;
  values: Value[];
}

/** Several things asked for in one answer stand under one question. */
export function byQuestion(values: readonly Value[]): Question[] {
  const questions: Question[] = [];
  for (const value of values) {
    const last = questions.at(-1);
    if (last?.question === value.question) last.values.push(value);
    else questions.push({ id: value.id, question: value.question, values: [value] });
  }
  return questions;
}

/** The answer, or why there is none. */
export function answerTo({ status, type, value }: Value): { text: string; isKnown: boolean } {
  if (status === "not_stated") return { text: demo.notStated, isKnown: false };
  if (status === "refused") return { text: demo.refused, isKnown: false };
  if (value === null) return { text: demo.unclear, isKnown: false };
  return { text: known(type, value), isKnown: true };
}

function known(type: Value["type"], value: NonNullable<Value["value"]>): string {
  if (typeof value === "object") return lineText(value);
  if (typeof value === "boolean") return value ? strings.json.yes : strings.json.no;
  if (typeof value === "number") return formatCount(value);
  return type === "date" && isDay(value) ? formatDate(value) : value;
}

function lineText({ quantity, unit, item, name }: Line): string {
  return `${amountOf(quantity, unit)}, ${item ?? name ?? demo.itemUnclear}`;
}

function amountOf(quantity: number | null, unit: string | null): string {
  if (quantity === null) return demo.amountUnclear;
  return unit ? formatAmount(quantity, unit) : formatCount(quantity);
}

/** What to look for in the words. Of a line that is its amount. */
export function spokenPart({ value }: Value): { value: Json; unit: string | null } {
  if (typeof value !== "object" || value === null) return { value, unit: null };
  return { value: value.quantity, unit: value.unit };
}
