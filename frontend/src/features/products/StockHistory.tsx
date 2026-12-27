import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Drawer } from "../../components/Drawer.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { Paged } from "../../components/Paged.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { formatChange, formatDateTime } from "../../format.ts";
import { unitOf } from "../../strings/counted.ts";
import { strings } from "../../strings/index.ts";
import { AddStock, WhoWaits } from "./AddStock.tsx";
import { Price } from "./Price.tsx";
import { PRODUCTS_KEY } from "./queries.ts";
import { StockTag } from "./StockTag.tsx";

type Product = Schemas["ProductDetail"];

const { products } = strings;

interface StockHistoryProps {
  product: Product;
  onChange: (product: Product) => void;
  onClose: () => void;
}

/** A drawer, not a page: the API cannot name a single product after a reload. */
export function StockHistory({ product, onChange, onClose }: StockHistoryProps) {
  const { name, aliases, available, unit } = product;
  return (
    <Drawer title={name} onClose={onClose}>
      <div className="details">
        <div className="split">
          <p className="figure">
            {available} {unitOf(available, unit)}
          </p>
          <StockTag available={available} />
        </div>
        {aliases.length > 0 && (
          <dl className="lines">
            <div>
              <dt className="muted">{products.aliases}</dt>
              <dd>{aliases.join(", ")}</dd>
            </div>
          </dl>
        )}
        <section>
          <h3>{products.price.title}</h3>
          <Price key={product.price_paise} product={product} onSaved={onChange} />
        </section>
        <section>
          <h3>{products.arrival.title}</h3>
          <AddStock product={product} onAdded={onChange} />
        </section>
        <section>
          <h3>{products.waiting.title}</h3>
          <WhoWaits product={product} />
        </section>
        <section>
          <h3>{products.history}</h3>
          <Movements product={product} />
        </section>
      </div>
    </Drawer>
  );
}

function Movements({ product: { id, unit } }: { product: Product }) {
  const query = usePages({
    queryKey: [...PRODUCTS_KEY, "movements", id],
    load: (cursor, signal) =>
      api("get", "/api/v1/products/{product_id}/movements", {
        path: { product_id: id },
        query: cursor,
        signal,
      }),
  });
  return (
    <Paged label={products.history} pages={query}>
      <QueryView query={query}>
        {(movements) =>
          movements.length === 0 ? (
            <EmptyState text={products.noHistory} />
          ) : (
            <ul className="lines">
              {movements.map((movement) => (
                <li key={movement.id}>
                  <Movement unit={unit} {...movement} />
                </li>
              ))}
            </ul>
          )
        }
      </QueryView>
    </Paged>
  );
}

type MovementProps = Schemas["MovementDetail"] & { unit: string };

function Movement({ change, reason, created_at, proposal_id, unit }: MovementProps) {
  return (
    <>
      <span>
        {proposal_id ? (
          <Link className="text-link" href={href("/approvals/:id", { id: proposal_id })}>
            {products.reasons[reason]}
          </Link>
        ) : reason === "adjustment" ? (
          products.byHand
        ) : (
          products.reasons[reason]
        )}
        <span className="muted small block">{formatDateTime(created_at)}</span>
      </span>
      <strong className="no-wrap">
        {formatChange(change)} {unitOf(Math.abs(change), unit)}
      </strong>
    </>
  );
}
