import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { Link, useSearchParam } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { DataTable, type Column } from "../../components/DataTable.tsx";
import { clearAll, hasAtMost, noMatch } from "../../components/emptyList.tsx";
import { Page } from "../../components/Page.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { Toolbar, type Filter } from "../../components/Toolbar.tsx";
import { formatPaise } from "../../format.ts";
import { unitOf } from "../../strings/counted.ts";
import { strings } from "../../strings/index.ts";
import { daysOf } from "../../components/period.ts";
import { attentionQuery, productsQuery } from "../dashboard/queries.ts";
import { NeedsStock } from "./NeedsStock.tsx";
import { MOST_IDS, PRODUCTS_KEY } from "./queries.ts";
import { StockHistory } from "./StockHistory.tsx";
import { NoneLeft } from "./NoneLeft.tsx";

type Product = Schemas["ProductDetail"];

const { products } = strings;
const LIST_ID = "products";

/** `daysLeft` is known only for what was ordered lately. */
function columnsFor(daysLeft: ReadonlyMap<string, number>): Column<Product>[] {
  return [
    { key: "name", header: products.product, cell: ({ name }) => name, phone: "title" },
    {
      key: "aliases",
      header: products.aliases,
      hasValue: ({ aliases }) => aliases.length > 0,
      cell: ({ aliases }) => <span className="muted">{aliases.join(", ")}</span>,
    },
    {
      key: "available",
      header: products.left,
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
      key: "price",
      header: products.price.title,
      isNumber: true,
      hasValue: ({ price_paise: price }) => price !== null,
      cell: ({ price_paise: price }) => (price === null ? "" : formatPaise(price)),
    },
    {
      key: "state",
      header: products.state,
      phone: "status",
      hasValue: ({ available }) => available === 0,
      cell: ({ available }) => available === 0 && <NoneLeft />,
    },
  ];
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
  const { data: attention } = useQuery(attentionQuery());
  const isNarrowed = Boolean(q || stock || ids.length > 0);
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
  const isEmpty = hasAtMost(0, query, isNarrowed);
  const choices: Filter[] = [
    {
      key: "ids",
      type: "fixed",
      label: products.show,
      value: idsText,
      shown: products.someOf(ids.length),
      onChange: setIds,
    },
  ];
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
        isOwner &&
        !isEmpty && (
          <Link className="button dark" href="/products/import">
            {products.import}
          </Link>
        )
      }
    >
      {!isEmpty && (
        <Toolbar search={{ label: products.search, value: q, onChange: setQ }} filters={choices} />
      )}
      {!isNarrowed && attention && <NeedsStock attention={attention} onOpen={setShown} />}
      <div id={LIST_ID} tabIndex={-1}>
        <DataTable
          label={products.title}
          columns={columnsFor(daysLeft)}
          query={query}
          empty={
            isNarrowed
              ? noMatch(products.noMatch, LIST_ID, () => {
                  setQ("");
                  setStock("");
                  clearAll(choices);
                })
              : {
                  icon: "products",
                  ...products.empty,
                  ...(isOwner && {
                    text: products.emptyForOwner,
                    children: (
                      <Link className="button dark" href="/products/import">
                        {products.import}
                      </Link>
                    ),
                  }),
                }
          }
          rowName={({ name }) => name}
          onOpen={setShown}
          menu={(product) => [
            { label: products.arrival.title, icon: "products", onSelect: () => setShown(product) },
            { label: products.history, icon: "history", onSelect: () => setShown(product) },
          ]}
        />
      </div>
      {shown && <StockHistory product={shown} onChange={setShown} onClose={() => setShown(null)} />}
    </Page>
  );
}
