import type { Schemas } from "../api/client.ts";

const reasons: Record<Schemas["StockReason"], string> = {
  opening_stock: "Opening stock",
  order: "Approved order",
  adjustment: "Adjustment",
};

export const products = {
  title: "Stock",
  intro: "Orders lower stock only after approval.",
  empty: "No products yet. An owner can import them from an Excel, CSV or PDF file.",
  someOf: (count: number) => (count === 1 ? "1 product" : `${count} products`),
  noMatch: "No products match. Try another search.",
  show: "Show",
  tabs: [
    { value: "", label: "All products" },
    { value: "in", label: "In stock" },
    { value: "out", label: "Out of stock" },
  ],
  search: "Product or other name",
  product: "Product",
  aliases: "Also called",
  level: "Level",
  inStock: "In stock",
  outOfStock: "Out of stock",
  history: "Stock history",
  noHistory: "No stock movements yet.",
  reasons,
  import: "Import products",
  viewAll: "View stock",
  importIntro: "You check every row before anything is saved.",
  importRules:
    "An import only adds products. A row is left out if its name or an alias is already saved.",
  importHint:
    "It needs a column of product names. Units, stock and other names are read too. Up to 500 rows and 2 MB.",
};
