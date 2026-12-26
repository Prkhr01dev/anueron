import { queryOptions } from "@tanstack/react-query";
import { api, type Schemas } from "../api/client.ts";
import type { Option } from "../components/Field.tsx";
import type { Json, JsonObject } from "../json.ts";
import { strings } from "../strings/index.ts";

type Product = Schemas["ProductDetail"];

/** The whole catalogue. */
export const catalogueQuery = queryOptions({
  queryKey: ["products", "names"],
  queryFn: loadCatalogue,
});

export const productNamesQuery = queryOptions({ ...catalogueQuery, select: namesOf });

/** What an ID inside a payload stands for, so people see and choose names. */
const REFERENCES = {
  product_id: {
    label: strings.references.product,
    query: productNamesQuery,
  },
};

export type Reference = (typeof REFERENCES)[keyof typeof REFERENCES];

export function referenceFor(key: string): Reference | undefined {
  return Object.hasOwn(REFERENCES, key) ? REFERENCES[key as keyof typeof REFERENCES] : undefined;
}

/** What a row is about comes before its amounts, in whatever order the database keeps them. */
export function partsOf(object: JsonObject): [string, Json][] {
  const parts = Object.entries(object);
  return [
    ...parts.filter(([key]) => referenceFor(key)),
    ...parts.filter(([key]) => !referenceFor(key)),
  ];
}

async function loadCatalogue({ signal }: { signal: AbortSignal }): Promise<Product[]> {
  const products: Product[] = [];
  let before: string | null = null;
  do {
    const query: { limit: number; before: string | null } = { limit: 100, before };
    const page = await api("get", "/api/v1/products", { query, signal });
    products.push(...page.items);
    before = page.next_before;
  } while (before);
  return products;
}

function namesOf(products: Product[]): Option[] {
  return products.map(({ id, name, unit }) => ({ value: id, label: `${name} (${unit})` }));
}
