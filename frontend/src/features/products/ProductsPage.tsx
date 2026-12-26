import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { Link, useSearchParam } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { Page } from "../../components/Page.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { Toolbar } from "../../components/Toolbar.tsx";
import { unitOf } from "../../strings/counted.ts";
import { strings } from "../../strings/index.ts";
import { daysOf } from "../../components/period.ts";
import { StockBar } from "../approvals/StockBar.tsx";
import { productsQuery } from "../dashboard/queries.ts";
import { PRODUCTS_KEY } from "./queries.ts";
import { StockHistory } from "./StockHistory.tsx";
import { StockTag } from "./StockTag.tsx";

type Product = Schemas["ProductDetail"];

const { products } = strings;
/** The server takes no more. */
const MOST_IDS = 100;

/** `most` fills the level bar, and `daysLeft` is known only for what was ordered lately. */
function columnsFor(most: number, daysLeft: ReadonlyMap<string, number>): Column<Product>[] {
  return [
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
      cell: ({ id, available, unit }) => {
        const days = available > 0 ? daysLeft.get(id) : undefined;
        return (
          <>
            <span className="stock-count">{available}</span> {unitOf(available, unit)}
            {days !== undefined && (
              <span className="faint small block">{strings.dashboard.wants.left(days)}</span>
            )}
          </>
        );
      },
    },
    {
      key: "level",
      header: products.level,
      phone: "status",
      cell: ({ available }) =>
        available > 0 ? (
          <StockBar before={most} after={available} />
        ) : (
          <StockTag available={available} />
        ),
    },
  ];
}

/** What has nothing left comes first. */
function outFirst(one: Product, other: Product): number {
  return Number(one.available > 0) - Number(other.available > 0);
}

/** From the dashboard's estimate, at the pace of the last 7 days. */
function useDaysLeft(): ReadonlyMap<string, number> {
  const { data } = useQuery(productsQuery({ days: daysOf("7d"), playbook: null, direction: null }));
  return new Map(
    data?.items.flatMap(({ id, days_left }) => (days_left === null ? [] : [[id, days_left]])),
  );
}

export function ProductsPage() {
  const [q, setQ] = useState("");
  const [stock, setStock] = useSearchParam("stock");
  const [idsText, setIds] = useSearchParam("ids");
  const ids = idsText ? idsText.split(",").slice(0, MOST_IDS) : [];
  const [shown, setShown] = useState<Product | null>(null);
  const isOwner = useUser().role === "owner";
  const daysLeft = useDaysLeft();
  const query = usePages({
    queryKey: [...PRODUCTS_KEY, "list", { q, stock, ids }],
    load: (cursor, signal) =>
      api("get", "/api/v1/products", {
        query: {
          ...cursor,
          ...(q && { q }),
          ...(ids.length > 0 && { id: ids }),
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
      views={
        <Segmented
          look="views"
          label={products.show}
          options={products.tabs}
          value={stock}
          onChange={setStock}
        />
      }
      aside={
        isOwner && (
          <Link className="button dark" href="/products/import">
            {products.import}
          </Link>
        )
      }
    >
      <Toolbar
        search={{ label: products.search, value: q, onChange: setQ }}
        filters={[
          {
            key: "ids",
            type: "fixed",
            label: products.show,
            value: idsText,
            shown: products.someOf(ids.length),
            onChange: setIds,
          },
        ]}
      />
      <DataTable
        label={products.title}
        columns={columnsFor(Math.max(0, ...(query.data ?? []).map((p) => p.available)), daysLeft)}
        compare={outFirst}
        query={query}
        empty={q || stock || ids.length > 0 ? products.noMatch : products.empty}
        rowName={({ name }) => name}
        onOpen={setShown}
        menu={(product) => [
          { label: products.arrival.title, icon: "products", onSelect: () => setShown(product) },
          { label: products.history, icon: "history", onSelect: () => setShown(product) },
        ]}
      />
      {shown && <StockHistory product={shown} onChange={setShown} onClose={() => setShown(null)} />}
    </Page>
  );
}
