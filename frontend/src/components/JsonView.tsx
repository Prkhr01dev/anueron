import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { partsOf, referenceFor, type Reference } from "../app/references.ts";
import { formatDate, humanise } from "../format.ts";
import { isDay, isJsonObject, type Json, type JsonObject } from "../json.ts";
import { strings } from "../strings/index.ts";
import { Facts } from "./Facts.tsx";

const { json } = strings;

/** Any payload or captured value, without knowing what it means. `name` is its key. */
export function JsonView({ name = "", value }: { name?: string; value: Json }) {
  if (value === null) return <span className="muted">{json.missing}</span>;
  if (Array.isArray(value)) {
    if (value.length === 0) return <span className="muted">{json.emptyList}</span>;
    if (value.every(isJsonObject)) return <Rows rows={value} />;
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

/** Lines of an order, for example. Every row shows every column, so a missing part stands out. */
function Rows({ rows }: { rows: JsonObject[] }) {
  const columns = partsOf(Object.assign({}, ...rows) as JsonObject).map(([key]) => key);
  return (
    <div className="table-scroll">
      <table className="payload">
        <thead>
          <tr>
            {columns.map((key) => (
              <th key={key}>{labelOf(key)}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index}>
              {columns.map((key) => (
                <td key={key} className={typeof row[key] === "number" ? "quantity" : undefined}>
                  <JsonView name={key} value={row[key] ?? null} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function labelOf(key: string): string {
  return referenceFor(key)?.label ?? humanise(key);
}

function ReferenceName({ reference, id }: { reference: Reference; id: string }) {
  const { data, isPending } = useQuery(reference.query);
  if (isPending) return strings.common.loading;
  return data?.find((option) => option.value === id)?.label ?? json.unknown(id);
}
