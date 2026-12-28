import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Bones } from "../../components/Bones.tsx";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { Notice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { formatDayTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { fileNameOf, type Typed } from "./billDraft.ts";
import { BillDrawer } from "./BillDrawer.tsx";
import { BillSheet } from "./BillSheet.tsx";
import { billQuery, orderQuery } from "./queries.ts";
import { WhatsAppDialog } from "./WhatsAppDialog.tsx";

const { bills: words, orders } = strings;

type Bill = Schemas["BillDetail"];
type Order = Schemas["OrderDetail"];

/** One bill as it is printed, and what can be done with it. */
export function BillPage({ id }: { id: string }) {
  const query = useQuery(billQuery(id));
  const { data: bill } = query;
  const [cannotPrint, setCannotPrint] = useState(false);
  return (
    <Page
      title={bill ? words.titled(bill.number) : words.bill}
      back={
        bill
          ? { href: href("/orders/:id", { id: bill.order_id }), label: orders.order }
          : { href: "/orders", label: orders.title }
      }
      aside={
        bill && (
          <Button
            look="dark"
            onClick={() => {
              if ("print" in window) window.print();
              else setCannotPrint(true);
            }}
          >
            {words.print}
          </Button>
        )
      }
    >
      {cannotPrint && <Notice>{words.cannotPrint}</Notice>}
      <QueryView
        query={query}
        missing={{ name: words.bill, list: { href: "/orders", label: orders.title } }}
        loading={
          <div className="bill-sheet">
            <Bones lines={9} />
          </div>
        }
      >
        {(shown) => <BillView bill={shown} />}
      </QueryView>
    </Page>
  );
}

function BillView({ bill }: { bill: Bill }) {
  const order = useQuery(orderQuery(bill.order_id));
  const [opened, setOpened] = useState<Order | null>(null);
  const [typed, setTyped] = useState<Typed>({});
  usePrintedName(fileNameOf(bill));
  const newer = newerThan(bill, order.data);
  const isReplaced = bill.is_replaced || newer !== undefined;
  return (
    <>
      <p className="muted small phone-only">{words.printHint}</p>
      {isReplaced ? (
        <Notice tone="attention">
          <p>{newer ? words.replacedBy(newer.number) : words.wasReplaced}</p>
          {newer && (
            <Link className="text-link" href={href("/bills/:id", { id: newer.id })}>
              {words.openNew}
            </Link>
          )}
        </Notice>
      ) : (
        <BillActions bill={bill} order={order} onCorrect={setOpened} />
      )}
      <BillSheet bill={bill} isReplaced={isReplaced} replacedBy={newer?.number} />
      {/* Here, because a newer bill takes the buttons away while the form still has to say so. */}
      {opened && (
        <BillDrawer
          order={opened}
          corrected={bill}
          typed={typed}
          onType={setTyped}
          onClose={() => setOpened(null)}
        />
      )}
    </>
  );
}

/** The bill that counts instead. An order from before this bill was made does not know it yet. */
function newerThan({ id }: Bill, order: Order | undefined): Schemas["BillBrief"] | undefined {
  const isKnown = order?.bills.some((each) => each.id === id);
  const last = order?.bills.at(-1);
  return isKnown && last?.id !== id ? last : undefined;
}

interface BillActionsProps {
  bill: Bill;
  /** A correction says how many bills the person saw, so it needs the order. */
  order: {
    data: Order | undefined;
    error: Error | null;
    isFetching: boolean;
    refetch: () => unknown;
  };
  onCorrect: (order: Order) => void;
}

function BillActions({ bill, order, onCorrect }: BillActionsProps) {
  const [isMessaging, setIsMessaging] = useState(false);
  const { data } = order;
  const isCurrent = data?.bills.at(-1)?.id === bill.id;
  return (
    <>
      {order.error && !data && (
        <Notice>
          <p>{words.orderFailed}</p>
          <Button size="small" isBusy={order.isFetching} onClick={() => void order.refetch()}>
            {strings.common.tryAgain}
          </Button>
        </Notice>
      )}
      <div className="bill-actions">
        <p className="muted small">
          <PlainText text={words.madeBy(bill.created_by, formatDayTime(bill.created_at))} />
        </p>
        <div className="actions">
          <Button isBusy={!isCurrent} onClick={() => data && onCorrect(data)}>
            {words.form.correct}
          </Button>
          <Button onClick={() => setIsMessaging(true)}>
            <Icon name="message" />
            {words.whatsApp.title}
          </Button>
        </div>
      </div>
      {isMessaging && <WhatsAppDialog bill={bill} onClose={() => setIsMessaging(false)} />}
    </>
  );
}

/** Only while printing: a customer's name must not stay in the browser's history. */
function usePrintedName(name: string): void {
  useEffect(() => {
    let before: string | null = null;
    const rename = () => {
      before ??= document.title;
      document.title = name;
    };
    const restore = () => {
      if (before !== null) document.title = before;
      before = null;
    };
    window.addEventListener("beforeprint", rename);
    window.addEventListener("afterprint", restore);
    return () => {
      restore();
      window.removeEventListener("beforeprint", rename);
      window.removeEventListener("afterprint", restore);
    };
  }, [name]);
}
