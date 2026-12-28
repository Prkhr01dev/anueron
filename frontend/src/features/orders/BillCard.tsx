import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { Section } from "../../components/Section.tsx";
import { formatDate, formatRupees, todayInIndia } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import type { Typed } from "./billDraft.ts";
import { BillDrawer } from "./BillDrawer.tsx";

const { bills: words } = strings;

type Order = Schemas["OrderDetail"];

/** The bill that counts, those it replaced, or the way to make the first one. */
export function BillCard({ order }: { order: Order }) {
  // As it was when the form opened: a refresh meanwhile must not change what the person decides on.
  const [opened, setOpened] = useState<Order | null>(null);
  const [typed, setTyped] = useState<Typed>({});
  const last = order.bills.at(-1);
  const replaced = order.bills.slice(0, -1).reverse();
  return (
    <Section title={words.bill}>
      <div className="bill-row">
        {last ? (
          <>
            <p>
              <strong>{last.number}</strong> · {dayOf(last)} ·{" "}
              <strong>{formatRupees(last.total_paise)}</strong>
            </p>
            <Link className="button" href={href("/bills/:id", { id: last.id })}>
              {words.open}
            </Link>
          </>
        ) : (
          <>
            <p>{words.none}</p>
            <Button
              look={order.stage === "handed_over" ? "dark" : "quiet"}
              onClick={() => setOpened(order)}
            >
              {words.make}
            </Button>
          </>
        )}
      </div>
      {replaced.length > 0 && (
        <details>
          <summary>{words.replacedOnes(replaced.length)}</summary>
          <ul className="items">
            {replaced.map((bill) => (
              <li key={bill.id}>
                <Link className="item" href={href("/bills/:id", { id: bill.id })}>
                  <span className="item-main">
                    {bill.number} · {dayOf(bill)} · {formatRupees(bill.total_paise)}
                  </span>
                  <span className="faint">{words.replaced}</span>
                </Link>
              </li>
            ))}
          </ul>
        </details>
      )}
      {opened && (
        <BillDrawer
          order={opened}
          corrected={null}
          typed={typed}
          onType={setTyped}
          onClose={() => setOpened(null)}
        />
      )}
    </Section>
  );
}

function dayOf({ created_at }: Schemas["BillBrief"]): string {
  return formatDate(todayInIndia(new Date(created_at)));
}
