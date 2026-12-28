import type { Schemas } from "../../api/client.ts";
import { formatAmount, formatChange } from "../../format.ts";
import { isJsonObject, type Json, type JsonObject } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { originalPayloadOf, payloadOf } from "./payload.ts";

type Value = Schemas["CheckedValue"];
type Proposal = Pick<Schemas["ProposalDetail"], "payload" | "original_payload" | "values">;

/** Orders name a quantity. A stock change can also be below zero. */
export type AmountKey = "quantity" | "change";

export interface Line {
  productId: string | null;
  /** Null while nobody knows it. */
  amount: number | null;
  /** What was said about it. Null for a line that a person added. */
  evidence: Value | null;
  /** The amount from the call, if a person has changed the line since. */
  before: { amount: number | null } | null;
}

export interface Lines {
  amountKey: AmountKey;
  lines: Line[];
}

/** The lines of an action that is about products, with the words behind each. Null for others. */
export function linesOf(proposal: Proposal): Lines | null {
  const items = itemsOf(payloadOf(proposal));
  const originals = itemsOf(originalPayloadOf(proposal));
  if (!items || !originals) return null;
  const amountKey = [...items, ...originals].some((item) => "change" in item)
    ? "change"
    : "quantity";
  const spoken = spokenLines(proposal.values, originals.length);
  const lines = items.map((item, index): Line => {
    const from = sourceOf(item, index, items, originals);
    const original = from === null ? undefined : originals[from];
    const amount = numberOf(item[amountKey]);
    const isSame =
      original?.product_id === item.product_id && numberOf(original?.[amountKey]) === amount;
    return {
      productId: textOf(item.product_id),
      amount,
      evidence: from === null ? null : (spoken[from] ?? null),
      before: original && !isSame ? { amount: numberOf(original[amountKey]) } : null,
    };
  });
  return { amountKey, lines };
}

/**
 * What was said, in the order of the call's own lines. What is not in the catalogue became no line.
 * It still did in requests from before 27 Dec 2026, which then have one for every value.
 */
function spokenLines(values: readonly Value[], count: number): Value[] {
  const all = values
    .filter(({ value }) => isLineItem(value as Json))
    .sort((one, other) => one.item_index - other.item_index);
  return all.length === count ? all : all.filter((value) => !isNotSold(value));
}

export function isNotSold({ review_reason: reason }: Pick<Value, "review_reason">): boolean {
  return reason === "no_match";
}

/** Which line of the call this one came from. A person can add, remove and change lines. */
function sourceOf(
  item: JsonObject,
  index: number,
  items: readonly JsonObject[],
  originals: readonly JsonObject[],
): number | null {
  // Two lines can both be without an item, and each has its own words.
  if (originals[index]?.product_id === item.product_id) return index;
  const same = originals.findIndex(({ product_id }) => product_id === item.product_id);
  if (same >= 0) return same;
  // Another product in the same place. The line it was may also have moved up or down.
  const replaced = originals[index];
  const hasGone = replaced && !items.some(({ product_id }) => product_id === replaced.product_id);
  return hasGone && items.length === originals.length ? index : null;
}

function itemsOf(payload: JsonObject): JsonObject[] | null {
  const { items } = payload;
  if (!Array.isArray(items) || !items.every(isJsonObject)) return null;
  return items.every((item) => "product_id" in item) ? items : null;
}

function isLineItem(value: Json): boolean {
  return isJsonObject(value) && "quantity" in value;
}

function numberOf(value: Json | undefined): number | null {
  return typeof value === "number" ? value : null;
}

function textOf(value: Json | undefined): string | null {
  return typeof value === "string" ? value : null;
}

/** A line while a person edits it. Everything is still text. */
export interface Draft {
  key: number;
  productId: string;
  amount: string;
}

export interface DraftProblem {
  product?: string;
  amount?: string;
}

/** What the server accepts too. It checks again. */
const MOST = 1_000_000;

export function draftsOf({ lines }: Lines): Draft[] {
  return lines.map(({ productId, amount }, key) => ({
    key,
    productId: productId ?? "",
    amount: amount === null ? "" : String(amount),
  }));
}

/** What is wrong with each line, by its key. Empty when all can be sent. */
export function problemsOf(
  drafts: readonly Draft[],
  amountKey: AmountKey,
): Map<number, DraftProblem> {
  const { problems } = strings.approvals;
  const found = new Map<number, DraftProblem>();
  for (const { key, productId, amount } of drafts) {
    const isTwice = drafts.some((other) => other.key < key && other.productId === productId);
    const number = numberFrom(amount);
    const isAllowed =
      number !== null && Math.abs(number) <= MOST && (amountKey === "change" ? number : number > 0);
    const problem: DraftProblem = {
      ...(!productId && { product: problems.noProduct }),
      ...(productId && isTwice && { product: problems.twice }),
      ...(!isAllowed && { amount: problems[amountKey] }),
    };
    if (problem.product || problem.amount) found.set(key, problem);
  }
  return found;
}

/** Only for drafts without a problem. */
export function payloadFrom(
  drafts: readonly Draft[],
  amountKey: AmountKey,
  address = "",
): JsonObject {
  return {
    // Left out when empty: an order that somebody collects goes nowhere.
    ...(address.trim() && { address: address.trim() }),
    items: drafts.map(({ productId, amount }) => ({
      product_id: productId,
      [amountKey]: numberFrom(amount),
    })),
  };
}

/** The answer about it in the call. Only where it is a part of what the request saves. */
export function saidAddress({ values }: Pick<Proposal, "values">): Value | null {
  return values.find(({ type, status }) => type === "address" && status !== "not_stated") ?? null;
}

/** Where the goods should go, as the request now has it. */
export function addressOf(payload: JsonObject): string {
  return textOf(payload.address) ?? "";
}

/** What approving would take below zero, which the server refuses. */
export interface Short {
  productId: string;
  name: string;
  asked: number;
  inStock: number;
}

export function shortOf({ preview }: Pick<Schemas["ProposalDetail"], "preview">): Short[] {
  return (preview?.effects ?? [])
    .filter(({ after }) => after < 0)
    .map(({ item_id, label, before, after }) => ({
      productId: item_id,
      name: label,
      asked: before - after,
      inStock: Math.max(0, before),
    }));
}

/** The line that a person has to look at first: an unclear one, then a short one. */
export function firstToCheck(lines: readonly Line[], short: readonly Short[]): number {
  const unclear = lines.findIndex(({ amount }) => amount === null);
  return Math.max(0, unclear >= 0 ? unclear : firstShort(lines, short));
}

/** -1 when none is short. */
export function firstShort(lines: readonly Line[], short: readonly Short[]): number {
  return lines.findIndex(({ productId }) => short.some((each) => each.productId === productId));
}

function numberFrom(text: string): number | null {
  const plain = text.trim().replace("−", "-");
  return /^[+-]?\d{1,7}$/.test(plain) ? Number(plain) : null;
}

/** "4 pieces", or "+4 pieces" for a change. Null while nobody knows it. */
export function amountText(amount: number | null, unit: string, amountKey: AmountKey) {
  if (amount === null) return null;
  const text = formatAmount(amount, unit);
  return amountKey === "quantity" ? text : text.replace(/^\S+/, formatChange(amount));
}
