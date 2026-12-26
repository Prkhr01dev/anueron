import type { ExportPath } from "../../api/download.ts";
import { urlOf } from "../../api/client.ts";
import type { CardOf, Filters } from "./assistant.ts";

/**
 * The filters that each screen reads from its address. `q` is never one of them: it can hold a
 * person's name, and an address ends up in histories and logs.
 */
const FILTERS = {
  today: ["date", "playbook"],
  approvals: ["date", "playbook"],
  calls: ["date", "playbook"],
  orders: ["date", "playbook"],
  contacts: ["kind"],
  products: [],
} as const satisfies Record<CardOf<"open">["screen"], readonly (keyof Filters)[]>;

export function screenLink({ screen, filters }: Pick<CardOf<"open">, "screen" | "filters">) {
  const query = Object.fromEntries(FILTERS[screen].map((name) => [name, filters[name]]));
  return urlOf(`/${screen}`, { query });
}

/**
 * What the file is asked for. It is fetched by the page and never linked: a link with `q` in it
 * would stay in the list of downloads, and an error would be saved as a file.
 */
export function exportOf({ kind, filters }: Pick<CardOf<"export">, "kind" | "filters">) {
  const given = Object.entries(filters).filter(([, value]) => value !== null);
  return {
    path: `/api/v1/${kind}/export.xlsx` as const satisfies ExportPath,
    query: Object.fromEntries(given) as Filters,
  };
}
