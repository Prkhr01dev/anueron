import type { Schemas } from "../../api/client.ts";
import { PlainText } from "../../components/PlainText.tsx";
import { formatAmount, formatCount, formatDate, formatPaise, todayInIndia } from "../../format.ts";
import { unitOf } from "../../strings/counted.ts";
import { strings } from "../../strings/index.ts";

const { sheet: words, bill: name } = strings.bills;

type Bill = Schemas["BillDetail"];

interface BillSheetProps {
  bill: Bill;
  isReplaced: boolean;
  /** The number of the bill that counts instead, if it is known. */
  replacedBy: string | undefined;
}

/** The paper itself, the same on the screen and printed. Every amount is the server's. */
export function BillSheet({ bill, isReplaced, replacedBy }: BillSheetProps) {
  return (
    <article className="bill-sheet">
      <header className="bill-ends">
        <div>
          <p className="bill-figure">
            <PlainText text={bill.seller} />
          </p>
          <div className="bill-label">
            {bill.seller_address && (
              <p>
                <PlainText text={bill.seller_address} />
              </p>
            )}
            {bill.seller_phone && <p>{words.phone(bill.seller_phone)}</p>}
            {bill.seller_gstin && <p>{words.gstin(bill.seller_gstin)}</p>}
          </div>
        </div>
        <div>
          <h2>{name}</h2>
          <p className="bill-label">{strings.shell.simulated}</p>
        </div>
      </header>
      {isReplaced && (
        <p className="bill-replaced">
          {replacedBy ? words.replacedBy(replacedBy) : strings.bills.wasReplaced}
        </p>
      )}
      <div className="bill-ends bill-part">
        <div>
          <p className="bill-label">{words.billTo}</p>
          <p>
            <strong>
              <PlainText text={bill.customer} />
            </strong>
          </p>
          {bill.address && (
            <p>
              <PlainText text={bill.address} />
            </p>
          )}
        </div>
        <dl className="bill-numbers">
          <dt>{words.number}</dt>
          <dd>{bill.number}</dd>
          <dt>{words.date}</dt>
          <dd>{formatDate(todayInIndia(new Date(bill.created_at)))}</dd>
        </dl>
      </div>
      <Lines lines={bill.lines} />
      <div className="bill-end">
        <Totals bill={bill} />
        <div className="bill-ends">
          <div>
            <Leaving dispatch={bill.dispatch} />
            {bill.note && (
              <>
                <p className="bill-label">{words.note}</p>
                <p>
                  <PlainText text={bill.note} />
                </p>
              </>
            )}
          </div>
          <div className="bill-sign">
            <p>
              <PlainText text={words.forSeller(bill.seller)} />
            </p>
            <p className="bill-label">{words.signature}</p>
          </div>
        </div>
        <p className="bill-label bill-part">{words.noInvoice}</p>
      </div>
    </article>
  );
}

// The roles repeat what the elements mean: browsers drop it where a phone lays them out anew.
function Lines({ lines }: Pick<Bill, "lines">) {
  return (
    <table className="bill-table" role="table">
      <thead role="rowgroup">
        <tr role="row">
          <th scope="col" role="columnheader">
            {words.item}
          </th>
          {[words.quantity, words.unit, words.price].map((head) => (
            <th key={head} scope="col" role="columnheader" className="bill-wide">
              {head}
            </th>
          ))}
          <th scope="col" role="columnheader">
            {words.amount}
          </th>
        </tr>
      </thead>
      <tbody role="rowgroup">
        {lines.map((line) => (
          <tr key={line.product_id} role="row">
            <td role="cell">
              <PlainText text={line.product_name} />
              <span className="bill-narrow">
                {words.times(formatAmount(line.quantity, line.unit), formatPaise(line.price_paise))}
              </span>
            </td>
            <td role="cell" className="bill-wide">
              {formatCount(line.quantity)}
            </td>
            <td role="cell" className="bill-wide bill-unit">
              <PlainText text={unitOf(line.quantity, line.unit)} />
            </td>
            <td role="cell" className="bill-wide">
              {formatPaise(line.price_paise)}
            </td>
            <td role="cell">{formatPaise(line.amount_paise)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Totals({ bill }: { bill: Bill }) {
  const { goods_paise: goods, discount_paise: discount, delivery_paise: delivery } = bill;
  return (
    <dl className="bill-totals">
      {(discount > 0 || delivery > 0) && (
        <div>
          <dt>{words.goods}</dt>
          <dd>{formatPaise(goods)}</dd>
        </div>
      )}
      {discount > 0 && (
        <div>
          <dt>{words.discount}</dt>
          <dd>{words.off(formatPaise(discount))}</dd>
        </div>
      )}
      {delivery > 0 && (
        <div>
          <dt>{words.delivery}</dt>
          <dd>{formatPaise(delivery)}</dd>
        </div>
      )}
      <div>
        <dt>
          <strong>{words.total}</strong>
        </dt>
        <dd className="bill-figure">{formatPaise(bill.total_paise)}</dd>
      </div>
    </dl>
  );
}

function Leaving({ dispatch }: Pick<Bill, "dispatch">) {
  if (!dispatch) return null;
  if (dispatch.way === "collected") return <p>{words.collected}</p>;
  return (
    <>
      <p>
        {words.vehicle} <strong>{dispatch.vehicle_number}</strong>
      </p>
      <p>
        {words.driver} <strong>{dispatch.driver && <PlainText text={dispatch.driver} />}</strong>
      </p>
    </>
  );
}
