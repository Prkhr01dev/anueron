import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { Link, useSearchParam } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { Page } from "../../components/Page.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { Toolbar } from "../../components/Toolbar.tsx";
import { strings } from "../../strings/index.ts";
import { PRODUCTS_KEY } from "./queries.ts";
import { StockHistory } from "./StockHistory.tsx";
import { StockTag } from "./StockTag.tsx";

type Product = Schemas["ProductDetail"];

const { products } = strings;

const COLUMNS: readonly Column<Product>[] = [
  { key: "name", header: products.product, cell: ({ name }) => name, phone: "title" },
  {
    key: "aliases",
    header: products.aliases,
    cell: ({ aliases }) => <span className="muted">{aliases.join(", ")}</span>,
  },
  {
    key: "available",
    header: products.inStock,
    phone: "detail",
    isNumber: true,
    cell: ({ available, unit }) => (
      <>
        <span className="stock-count">{available}</span> {unit}
      </>
    ),
  },
  {
    key: "level",
    header: products.level,
    phone: "status",
    cell: ({ available }) => <StockTag available={available} />,
  },
];

export function ProductsPage() {
  const [q, setQ] = useState("");
  const [stock, setStock] = useSearchParam("stock");
  const [shown, setShown] = useState<Product | null>(null);
  const isOwner = useUser().role === "owner";
  const query = usePages({
    queryKey: [...PRODUCTS_KEY, "list", { q, stock }],
    load: (cursor, signal) =>
      api("get", "/api/v1/products", {
        query: {
          ...cursor,
          ...(q && { q }),
          ...(stock === "in" && { in_stock: true }),
          ...(stock === "out" && { in_stock: false }),
        },
        signal,
      }),
  });
  return (
    <Page
      title={products.title}
      intro={products.intro}
      aside={
        isOwner && (
          <Link className="button dark" href="/products/import">
            {products.import}
          </Link>
        )
      }
    >
      <div className="list-controls">
        <Segmented
          label={products.show}
          options={products.tabs}
          value={stock}
          onChange={setStock}
        />
        <Toolbar search={{ label: products.search, value: q, onChange: setQ }} />
      </div>
      <DataTable
        label={products.title}
        columns={COLUMNS}
        query={query}
        empty={q || stock ? products.noMatch : products.empty}
        rowName={({ name }) => name}
        onOpen={setShown}
        menu={(product) => [
          { label: products.history, icon: "history", onSelect: () => setShown(product) },
        ]}
      />
      {shown && <StockHistory product={shown} onClose={() => setShown(null)} />}
    </Page>
  );
}
