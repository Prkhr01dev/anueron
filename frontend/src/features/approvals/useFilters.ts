import { useState } from "react";
import { urlOf } from "../../api/client.ts";
import { navigate, useSearchParam } from "../../app/router.tsx";
import { formatDays } from "../../components/period.ts";
import type { Filter } from "../../components/Toolbar.tsx";
import { useLinkedDays } from "../../components/useLinkedDays.ts";
import { formatDate } from "../../format.ts";
import { dayFrom } from "../../json.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";

const { approvals, calls } = strings;

export type View = keyof typeof approvals.viewNames;

/** What the address asks for, and the search. */
export function useFilters(onChange: () => void, decidedSince: string | undefined) {
  // Not in the address: a search can hold a person's name.
  const [q, setQ] = useState("");
  const [status] = useSearchParam("status");
  const [dayParam] = useSearchParam("date");
  const [playbook] = useSearchParam("playbook");
  const [directionParam] = useSearchParam("direction");
  const [messageParam] = useSearchParam("message");
  const [changedParam] = useSearchParam("changed");
  const { days, filters: dayFilters } = useLinkedDays((none) => change(none));
  const [decidedFromParam] = useSearchParam("decided_from");
  const [decidedToParam] = useSearchParam("decided_to");
  const date = dayFrom(dayParam);
  const decidedFrom = dayFrom(decidedFromParam);
  const decidedTo = dayFrom(decidedToParam);
  const direction = knownKey(calls.directions, directionParam);
  const hasProblem = messageParam === "problem";
  const isChanged = changedParam === "yes";
  // Links from other screens ask for one decision, or for everything.
  const shown = knownKey(approvals.shownStatuses, status);
  const view: View | null = shown ? null : (knownKey(approvals.viewNames, status) ?? "waiting");

  /** Goes back to the list. Reads the address itself, because several may change at once. */
  function change(values: Record<string, string>): void {
    onChange();
    const current = Object.fromEntries(new URLSearchParams(location.search));
    navigate(`/approvals${searchOf({ ...current, ...values })}`, { replace: true });
  }

  /** One that came with a link. It can only be taken away. */
  function linked(key: string, label: string, name: string | null): Filter {
    const value = name ?? "";
    const clear = () => change({ [key]: "" });
    return { key, type: "fixed", label, value, shown: value, onChange: clear };
  }

  function decidedDays(): Filter[] {
    if (!decidedFrom || !decidedTo) return [];
    const shown = formatDays({ first: decidedFrom, last: decidedTo });
    const onChange = () => change({ decided_from: "", decided_to: "" });
    return [
      {
        key: "decided",
        type: "fixed",
        label: approvals.decidedDays,
        value: shown,
        shown,
        onChange,
      },
    ];
  }

  return {
    view,
    setView: (next: View) => change({ status: next === "waiting" ? "" : next }),
    /** For links to one request, which keep the list as it is. */
    search: searchOf({
      status: shown ?? (view === "waiting" ? "" : (view ?? "")),
      date: date ?? "",
      playbook,
      direction: direction ?? "",
      from: days.from ?? "",
      to: days.to ?? "",
      decided_from: decidedFrom ?? "",
      decided_to: decidedTo ?? "",
      message: hasProblem ? "problem" : "",
      changed: isChanged ? "yes" : "",
    }),
    /** Narrower than its view. */
    isFiltered:
      q !== "" ||
      playbook !== "" ||
      [date, direction, days.from, decidedFrom].some((value) => value !== null) ||
      hasProblem ||
      isChanged,
    filters: {
      status: statusOf(shown ?? view),
      is_open: view === "waiting" ? true : view === "decided" ? false : null,
      q: q || null,
      date,
      playbook: playbook || null,
      direction,
      ...days,
      // The view shows the same days as its count.
      decided_from: decidedFrom ?? (view === "decided" ? (decidedSince ?? null) : null),
      decided_to: decidedTo,
      has_message_problem: hasProblem || null,
      is_changed: isChanged || null,
    },
    q,
    setQ: (text: string) => {
      onChange();
      setQ(text);
    },
    playbook,
    setPlaybook: (id: string) => change({ playbook: id }),
    linkedFilters: [
      linked("status", approvals.shownStatus, shown && approvals.shownStatuses[shown]),
      ...dayFilters,
      ...decidedDays(),
      linked("date", calls.dayFilter, date && formatDate(date)),
      linked("direction", calls.direction, direction && calls.directions[direction]),
      linked("message", approvals.messages, hasProblem ? approvals.messageProblem : null),
      linked("changed", approvals.beforeApproval, isChanged ? approvals.changed : null),
    ],
  };
}

function statusOf(shown: string | null) {
  return knownKey(approvals.statuses, shown ?? "");
}

function searchOf(values: Record<string, string>): string {
  const query = Object.fromEntries(Object.entries(values).filter(([, value]) => value));
  return urlOf("", { query });
}
