import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { catalogueQuery } from "../../app/references.ts";
import { isJsonObject, type Json } from "../../json.ts";
import type { Line } from "./lines.ts";

export interface NamedLine extends Line {
  /** Null while it is not known, or when no item was found. */
  name: string | null;
  unit: string;
  /** In stock now. Null until the catalogue has been read. */
  available: number | null;
}

/** Names come from the call's own values first, so a request can be read before the catalogue. */
export function useNamedLines(lines: readonly Line[]) {
  const { data: catalogue } = useQuery({ ...catalogueQuery, enabled: lines.length > 0 });
  const named = lines.map((line): NamedLine => {
    const product = catalogue?.find(({ id }) => id === line.productId);
    const said = spokenItem(line);
    return {
      ...line,
      name: product?.name ?? said.name,
      unit: product?.unit ?? said.unit,
      available: product?.available ?? null,
    };
  });
  return { named, catalogue };
}

/** Everybody who shows the evidence of a line needs its unit as it was said. */
export function spokenAmount({ evidence }: Pick<Line, "evidence">): {
  value: Json;
  unit: string | null;
} {
  const value = (evidence?.value ?? null) as Json;
  if (!isJsonObject(value)) return { value: null, unit: null };
  const { quantity = null, unit } = value;
  return { value: quantity, unit: typeof unit === "string" ? unit : null };
}

function spokenItem({ evidence, productId }: Line): { name: string | null; unit: string } {
  const value: Schemas["CheckedValue"]["value"] = evidence?.value ?? null;
  if (!isJsonObject(value as Json)) return { name: null, unit: "" };
  const { item, item_id, name, unit } = value as Record<string, Json>;
  const isSame = item_id === productId && typeof item === "string";
  // Without a match in the catalogue, what the caller called it still helps.
  const heard = productId === null && typeof name === "string" ? name : null;
  return { name: isSame ? item : heard, unit: typeof unit === "string" ? unit : "" };
}
