import type { Schemas } from "../api/client.ts";

const reasons: Record<Schemas["StockReason"], string> = {
  opening_stock: "Opening stock",
  order: "Approved order",
  adjustment: "Adjustment",
};

export const products = {
  title: "Products and stock",
  intro: "Available stock already leaves out what approved orders have reserved.",
  empty: "No products yet. An owner can import them from a CSV file.",
  alsoCalled: (aliases: string[]) => `Also called ${aliases.join(", ")}`,
  available: (quantity: number, unit: string) => `${quantity} ${unit} available`,
  outOfStock: "Out of stock",
  history: "Stock history",
  historyOf: (name: string) => `Stock history: ${name}`,
  noHistory: "No stock movements yet.",
  reasons,
  approval: "See the approval",
  import: "Import products",
  importIntro: "Add new products with their opening stock.",
  importRules:
    "An import only adds products. A row is left out if its name or an alias is already saved.",
  importHint:
    "Columns: name, unit and stock, and optionally aliases, separated by semicolons. Up to 500 rows. The first row names the columns.",
};
