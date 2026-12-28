import type { Role, Schemas } from "../../api/client.ts";
import { ApiError } from "../../api/errors.ts";
import { strings } from "../../strings/index.ts";
import { shortOf } from "./lines.ts";

const listOfNames = new Intl.ListFormat("en-IN");

const { approvals } = strings;

export type Decision = Schemas["Decision"];
export type Checked = Pick<
  Schemas["ProposalDetail"],
  "status" | "approver" | "warnings" | "preview"
>;

/** The server checks this again. Here it only decides what to offer. */
export function mayDecide(role: Role, { approver }: Pick<Checked, "approver">): boolean {
  return role === "owner" || approver === "manager";
}

/** Never from data that may be old, and never what the server has to refuse. */
export function canApprove(role: Role, proposal: Checked, isOld: boolean): boolean {
  return proposal.status === "ready" && mayDecide(role, proposal) && !shortText(proposal) && !isOld;
}

/** Whether it can be picked. What still needs review is then left out, with the reason. */
export function canSelect(role: Role, proposal: Pick<Checked, "approver" | "status">): boolean {
  const { status } = proposal;
  return (status === "ready" || status === "needs_review") && mayDecide(role, proposal);
}

/** Without the server's sentence for each short product: `shortText` says it with both numbers. */
export function warningsOf({ warnings, preview }: Pick<Checked, "warnings" | "preview">): string[] {
  const shortages = (preview?.effects ?? [])
    .filter(({ after }) => after < 0)
    .map(({ label, before, unit }) => `${label}: only ${before} ${unit} available.`);
  const others = (preview?.warnings ?? []).filter((text) => !shortages.includes(text));
  return [...warnings, ...others];
}

/** One sentence for equal reasons, with the names of everything that it is about. */
export function joinEqual(warnings: readonly string[]): string[] {
  const namesOf = new Map<string, string[]>();
  for (const warning of warnings) {
    // The server writes the name of the product first, and no reason has a colon of its own.
    const end = warning.lastIndexOf(": ");
    const reason = warning.slice(end < 0 ? 0 : end + 2);
    const names = namesOf.get(reason) ?? [];
    if (end >= 0) names.push(warning.slice(0, end));
    namesOf.set(reason, names);
  }
  return [...namesOf].map(([reason, names]) =>
    names.length === 0 ? reason : `${listOfNames.format(names)}: ${reason}`,
  );
}

/** "12 asked, 3 in stock", or how many products are short. Null when there is enough of all. */
export function shortText(proposal: Pick<Checked, "preview">): string | null {
  const [first, ...others] = shortOf(proposal);
  if (!first) return null;
  const { short } = approvals;
  return others.length > 0 ? short.several(others.length + 1) : short.one(first);
}

/** Why a request cannot be decided together with others, or null when it can. */
export function reasonToLeaveOut(proposal: Checked, decision: Decision, role: Role): string | null {
  const { status } = proposal;
  if (status !== "ready") return approvals.bulk.leftOut[status];
  if (!mayDecide(role, proposal)) return approvals.ownerOnly;
  // A person has to look at these one by one. Declining changes nothing, so it needs no care.
  return decision === "approved" ? (shortText(proposal) ?? warningsOf(proposal)[0] ?? null) : null;
}

/**
 * What approving all of them would leave. The server previews each one alone, from the same stock,
 * so their changes add up.
 */
export function totalsOf(proposals: readonly Pick<Checked, "preview">[]): Schemas["Effect"][] {
  const totals = new Map<string, Schemas["Effect"]>();
  for (const effect of proposals.flatMap(({ preview }) => preview?.effects ?? [])) {
    const key = effect.item_id;
    const total = totals.get(key);
    const change = effect.after - effect.before;
    totals.set(key, total ? { ...total, after: total.after + change } : effect);
  }
  return [...totals.values()];
}

export interface Outcome {
  state: "sending" | "done" | "refused" | "unknown" | "not_sent";
  /** What the server said, when it did not work. */
  message?: string;
}

/** What came of all of them, for somebody who has left and cannot see each one. */
export function summaryOfAll(decision: Decision, outcomes: Iterable<Outcome>): string {
  const { done, others } = approvals.bulk;
  const counts = new Map<Outcome["state"], number>();
  for (const { state } of outcomes) counts.set(state, (counts.get(state) ?? 0) + 1);
  const count = (state: Outcome["state"]) => counts.get(state) ?? 0;
  return [
    done[decision](count("done")),
    ...(["refused", "unknown", "not_sent"] as const)
      .filter((state) => count(state) > 0)
      .map((state) => others[state](count(state))),
  ].join(" ");
}

/**
 * Sends one at a time and reports each. A refusal does not stop the others. After a request whose
 * result is not known, nothing more is sent, and nothing is ever sent twice.
 */
export async function decideEach<Item extends { id: string }>(
  items: readonly Item[],
  send: (item: Item) => Promise<unknown>,
  report: (id: string, outcome: Outcome) => void,
  signal: AbortSignal,
): Promise<void> {
  let mayGoOn = true;
  for (const item of items) {
    if (!mayGoOn || signal.aborted) {
      report(item.id, { state: "not_sent" });
      continue;
    }
    report(item.id, { state: "sending" });
    try {
      await send(item);
      report(item.id, { state: "done" });
    } catch (cause) {
      const isRefused = cause instanceof ApiError && cause.status >= 400 && cause.status < 500;
      const message = cause instanceof Error ? cause.message : strings.errors.unexpected;
      report(item.id, { state: isRefused ? "refused" : "unknown", message });
      mayGoOn = isRefused && cause.status !== 401;
    }
  }
}
