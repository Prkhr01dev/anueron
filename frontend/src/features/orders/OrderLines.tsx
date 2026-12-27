import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { urlOf, type Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { formatCount } from "../../format.ts";
import type { Json } from "../../json.ts";
import { unitOf } from "../../strings/counted.ts";
import { strings } from "../../strings/index.ts";
import { linesOf } from "../approvals/lines.ts";
import { Proof } from "../approvals/Proof.tsx";
import { proposalQuery } from "../approvals/queries.ts";
import { spokenAmount } from "../approvals/useNamedLines.ts";
import { callQuery } from "../calls/queries.ts";
import { VoiceStrip } from "../evidence/VoiceStrip.tsx";

const { approvals, orders } = strings;

type Order = Schemas["OrderDetail"];

/** What was ordered, line by line, with the words behind the chosen line and behind the day. */
export function OrderLines({ order }: { order: Order }) {
  const [chosen, setChosen] = useState({ line: 0, plays: 0 });
  const proposal = useQuery(proposalQuery(order.proposal_id));
  const call = useQuery(callQuery(order.call_id));
  const line = order.lines[chosen.line];
  return (
    <>
      <table className="ledger with-units">
        <thead>
          <tr>
            <th className="amount">{orders.quantityHead}</th>
            <th>{approvals.lines.item}</th>
          </tr>
        </thead>
        <tbody>
          {order.lines.map(({ product_id, product_name, quantity, unit }, index) => (
            <tr key={product_id} className={index === chosen.line ? "on" : undefined}>
              <td className="amount">
                <button
                  type="button"
                  aria-pressed={index === chosen.line}
                  aria-label={approvals.lines.playProof(orders.item(product_name, quantity, unit))}
                  onClick={() => setChosen(({ plays }) => ({ line: index, plays: plays + 1 }))}
                >
                  {formatCount(quantity)}
                </button>{" "}
                {unitOf(quantity, unit)}
              </td>
              <td>
                <Link
                  className="plain-link"
                  href={urlOf("/products", { query: { ids: product_id } })}
                >
                  {product_name}
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <QueryView query={proposal}>
        {({ values, ...rest }) => {
          const evidence =
            linesOf({ values, ...rest })?.lines.find(
              ({ productId }) => productId === line?.product_id,
            )?.evidence ?? null;
          return (
            <>
              {evidence && line ? (
                <Proof
                  evidence={evidence}
                  name={orders.item(line.product_name, line.quantity, line.unit)}
                  {...spokenAmount({ evidence })}
                  callId={order.call_id}
                  lines={call.data?.transcript}
                  plays={chosen.plays}
                />
              ) : (
                <p className="muted">{orders.wordsGone}</p>
              )}
              <DayProof order={order} values={values} heard={evidence?.quotes ?? []} />
              <AddressProof order={order} values={values} />
            </>
          );
        }}
      </QueryView>
    </>
  );
}

interface DayProofProps {
  order: Order;
  values: readonly Schemas["CheckedValue"][];
  /** What the strip above plays already. */
  heard: readonly Schemas["Quote"][];
}

/** Where it goes, and the words behind it unless a person set another place. */
function AddressProof({ order, values }: Omit<DayProofProps, "heard">) {
  if (!order.address) return <p className="muted">{orders.noAddress}</p>;
  const said = values.find(({ type, value }) => type === "address" && value === order.address);
  return (
    <>
      <h3>{orders.address}</h3>
      <p>
        <strong>
          <PlainText text={order.address} />
        </strong>
        {!said && <span className="muted small block">{orders.addressByPerson}</span>}
      </p>
      {said && said.quotes.length > 0 && (
        <VoiceStrip
          valueId={said.id}
          name={orders.address}
          callId={order.call_id}
          quotes={said.quotes}
          value={said.value as Json}
        />
      )}
    </>
  );
}

/** The words behind the day, unless the strip above already has them. */
function DayProof({ order, values, heard }: DayProofProps) {
  if (order.needed_by_unclear) return <p className="muted">{orders.dayUnclear}</p>;
  const said = values.find(
    ({ status, value }) => status === "verified" && value === order.needed_by,
  );
  if (!order.needed_by || !said || said.quotes.length === 0) return null;
  const isHeard = said.quotes.every(({ utterance_id: id }) =>
    heard.some(({ utterance_id }) => utterance_id === id),
  );
  if (isHeard) return <p className="muted">{orders.sameWords(order.needed_by)}</p>;
  return (
    <>
      <h3>{orders.neededBy}</h3>
      <VoiceStrip
        valueId={said.id}
        name={orders.neededBy}
        callId={order.call_id}
        quotes={said.quotes}
        value={said.value as Json}
      />
    </>
  );
}
