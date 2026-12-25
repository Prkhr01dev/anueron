import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { partsOf, referenceFor, type Reference } from "../app/references.ts";
import { formatDate, humanise } from "../format.ts";
import { isDay, isJsonObject, type Json } from "../json.ts";
import { strings } from "../strings/index.ts";
import { Facts } from "./Facts.tsx";

const { json } = strings;

/** Any payload or captured value, without knowing what it means. `name` is its key. */
export function JsonView({ name = "", value }: { name?: string; value: Json }) {
  if (value === null) return <span className="muted">{json.missing}</span>;
  if (Array.isArray(value)) {
    if (value.length === 0) return <span className="muted">{json.emptyList}</span>;
    return (
      <ol className="rows">
        {value.map((item, index) => (
          <li key={index}>
            <JsonView value={item} />
          </li>
        ))}
      </ol>
    );
  }
  if (isJsonObject(value)) {
    const facts = partsOf(value).map(([key, part]): [string, ReactNode] => [
      labelOf(key),
      <JsonView key={key} name={key} value={part} />,
    ]);
    return <Facts facts={Object.fromEntries(facts)} />;
  }
  if (typeof value === "boolean") return value ? json.yes : json.no;
  const reference = referenceFor(name);
  if (reference) return <ReferenceName reference={reference} id={String(value)} />;
  return isDay(value) ? formatDate(value) : String(value);
}

export function labelOf(key: string): string {
  return referenceFor(key)?.label ?? humanise(key);
}

function ReferenceName({ reference, id }: { reference: Reference; id: string }) {
  const { data, isPending } = useQuery(reference.query);
  if (isPending) return strings.common.loading;
  return data?.find((option) => option.value === id)?.label ?? json.unknown(id);
}
