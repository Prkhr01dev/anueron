import { api, type Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { Dialog } from "../../components/Dialog.tsx";
import { PagedList } from "../../components/PagedList.tsx";
import { formatChange, formatDateTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { PRODUCTS_KEY } from "./queries.ts";

const { products, common } = strings;

interface StockHistoryProps {
  product: Schemas["ProductDetail"];
  onClose: () => void;
}

/** A dialog, not a page: the API cannot name a single product after a reload. */
export function StockHistory({ product: { id, name, unit }, onClose }: StockHistoryProps) {
  return (
    <Dialog title={products.historyOf(name)} onClose={onClose}>
      <div className="stack">
        <PagedList
          label={products.historyOf(name)}
          empty={products.noHistory}
          queryKey={[...PRODUCTS_KEY, "movements", id]}
          load={(cursor, signal) =>
            api("get", "/api/v1/products/{product_id}/movements", {
              path: { product_id: id },
              query: cursor,
              signal,
            })
          }
        >
          {({ change, reason, created_at, proposal_id }) => (
            <div className="list-row">
              <span className="list-main">
                <strong>{products.reasons[reason]}</strong>
                <span className="muted">{formatDateTime(created_at)}</span>
                {proposal_id && (
                  <Link className="text-link" href={href("/approvals/:id", { id: proposal_id })}>
                    {products.approval}
                  </Link>
                )}
              </span>
              <span>
                {formatChange(change)} {unit}
              </span>
            </div>
          )}
        </PagedList>
        <Button onClick={onClose}>{common.close}</Button>
      </div>
    </Dialog>
  );
}
