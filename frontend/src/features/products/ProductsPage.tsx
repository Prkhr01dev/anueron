import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { Page } from "../../components/Page.tsx";
import { PagedList } from "../../components/PagedList.tsx";
import { Tag } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";
import { PRODUCTS_KEY } from "./queries.ts";
import { StockHistory } from "./StockHistory.tsx";

type Product = Schemas["ProductDetail"];

const { products } = strings;

export function ProductsPage() {
  const [shown, setShown] = useState<Product | null>(null);
  const isOwner = useUser().role === "owner";
  return (
    <Page
      title={products.title}
      intro={products.intro}
      aside={
        isOwner && (
          <Link className="button quiet" href="/products/import">
            {products.import}
          </Link>
        )
      }
    >
      <PagedList
        label={products.title}
        empty={products.empty}
        queryKey={[...PRODUCTS_KEY, "list"]}
        load={(cursor, signal) => api("get", "/api/v1/products", { query: cursor, signal })}
      >
        {(product) => <ProductRow product={product} onHistory={() => setShown(product)} />}
      </PagedList>
      {shown && <StockHistory product={shown} onClose={() => setShown(null)} />}
    </Page>
  );
}

function ProductRow({ product, onHistory }: { product: Product; onHistory: () => void }) {
  const { name, aliases, available, unit } = product;
  return (
    <div className="list-row">
      <span className="list-main">
        <strong>{name}</strong>
        {aliases.length > 0 && <span className="muted">{products.alsoCalled(aliases)}</span>}
      </span>
      <span className="row-side">
        {available > 0 ? (
          <span>{products.available(available, unit)}</span>
        ) : (
          <Tag tone="attention" text={products.outOfStock} />
        )}
        <Button aria-label={products.historyOf(name)} onClick={onHistory}>
          {products.history}
        </Button>
      </span>
    </div>
  );
}
