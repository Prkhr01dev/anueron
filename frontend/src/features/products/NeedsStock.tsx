import { useQuery } from "@tanstack/react-query";
import { useId } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { unitOf } from "../../strings/counted.ts";
import { strings } from "../../strings/index.ts";
import { needHref } from "../dashboard/NeedsYou.tsx";
import { sharesOf } from "./needs.ts";
import { MOST_IDS, PRODUCTS_KEY } from "./queries.ts";

type Product = Schemas["ProductDetail"];

const { products, dashboard } = strings;
const { needsStock: text } = products;

interface NeedsStockProps {
  attention: Schemas["Attention"];
  onOpen: (product: Product) => void;
}

/** What to buy first. Nothing is shown while nothing is short. */
export function NeedsStock({ attention, onOpen }: NeedsStockProps) {
  const { empty_products: emptyCount, running_out: soon } = attention;
  const titleId = useId();
  const shares = sharesOf(emptyCount, soon.length);
  const soonIds = soon.slice(0, shares.soon).map(({ id }) => id);
  const empty = useNamed({ in_stock: false, limit: shares.empty }, shares.empty > 0);
  const runningOut = useNamed({ id: soonIds }, soonIds.length > 0);
  const daysLeft = new Map(soon.map(({ id, days_left }) => [id, days_left]));
  // Between two answers something can have moved from one list to the other.
  const shown = [
    ...empty.filter(({ available }) => available === 0),
    ...soonIds.flatMap((id) => runningOut.find((each) => each.id === id && each.available) ?? []),
  ];
  if (shown.length === 0) return null;
  return (
    <section className="needs-stock" aria-labelledby={titleId}>
      <h2 id={titleId}>{text.title}</h2>
      <ul>
        {shown.map((product) => (
          <li key={product.id}>
            <span>
              <strong>{product.name}</strong>
              <span className="small block">{leftOf(product, daysLeft.get(product.id))}</span>
            </span>
            <Button aria-label={text.add(product.name)} onClick={() => onOpen(product)}>
              {products.arrival.add}
            </Button>
          </li>
        ))}
      </ul>
      {(emptyCount > shares.empty || soon.length > shares.soon) && (
        <p className="small">
          {emptyCount > shares.empty && (
            <Link className="text-link" href={needHref("empty_products", attention)}>
              {text.allEmpty(emptyCount)}
            </Link>
          )}
          {soon.length > shares.soon && (
            <Link className="text-link" href={needHref("running_out", attention)}>
              {soon.length > MOST_IDS
                ? text.someSoon(MOST_IDS, soon.length)
                : text.allSoon(soon.length)}
            </Link>
          )}
        </p>
      )}
    </section>
  );
}

function leftOf({ available, unit }: Product, days: number | undefined): string {
  if (available === 0) return text.none;
  const left = text.left(`${String(available)} ${unitOf(available, unit)}`);
  return days === undefined ? left : `${left}, ${dashboard.wants.left(days)}`;
}

/** The table says when the products cannot be read. */
function useNamed(
  query: { in_stock?: boolean; id?: string[]; limit?: number },
  enabled: boolean,
): readonly Product[] {
  const { data } = useQuery({
    queryKey: [...PRODUCTS_KEY, "needs-stock", query],
    queryFn: ({ signal }) => api("get", "/api/v1/products", { query, signal }),
    enabled,
  });
  return (enabled && data?.items) || [];
}
