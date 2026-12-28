import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, urlOf, type Schemas } from "../../api/client.ts";
import { isApiError, problemsOf } from "../../api/errors.ts";
import { problemOf } from "../../api/fieldNames.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { moveFocus } from "../../app/announce.ts";
import { href } from "../../app/match.ts";
import { Link, navigate } from "../../app/router.tsx";
import { Bones } from "../../components/Bones.tsx";
import { Button } from "../../components/Button.tsx";
import { Drawer } from "../../components/Drawer.tsx";
import { TextArea, TextField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { Notice } from "../../components/Notice.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { formatAmount, formatPaise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import {
  billFrom,
  draftFrom,
  isUnnamed,
  withTyped,
  type BillDraft,
  type Priced,
  type SellerPart,
  type Typed,
} from "./billDraft.ts";
import { estimateOf } from "./money.ts";
import { billQuery, lastSellerQuery, ORDERS_KEY, orderQuery } from "./queries.ts";
import { CheckNotice, isAllBeside, SendButton, useFirstProblem } from "./SendParts.tsx";
import { useOrderCheck } from "./useOrderCheck.ts";

const { form: words } = strings.bills;
const TAKEN_ID = "bill-taken";
const LONGEST_AMOUNT = 20;
const SELLER_PARTS = Object.keys(words.parts) as SellerPart[];
const CHARGES = ["delivery", "discount", "note"] as const;

interface BillDrawerProps {
  /** As it was when the form opened. */
  order: Schemas["OrderDetail"];
  /** The bill to start from. Null for the first one. */
  corrected: Schemas["BillDetail"] | null;
  /** Kept by the page, so that closing the form loses nothing. */
  typed: Typed;
  onType: (typed: Typed) => void;
  onClose: () => void;
}

/** Asks for each price and what is added or taken off. The server works the bill out. */
export function BillDrawer(props: BillDrawerProps) {
  const { corrected, onClose } = props;
  const [isBusy, setIsBusy] = useState(false);
  const seller = useQuery({ ...lastSellerQuery, enabled: !corrected });
  return (
    <Drawer title={corrected ? words.correct : words.make} isBusy={isBusy} onClose={onClose}>
      {/* Sending before they are here would leave them off the bill. */}
      {!corrected && seller.isPending ? (
        <Bones />
      ) : (
        <BillForm {...props} seller={seller.data} onBusy={setIsBusy} />
      )}
    </Drawer>
  );
}

interface BillFormProps extends BillDrawerProps {
  /** Undefined when it could not be loaded, or is not needed. */
  seller: Schemas["SellerDetails"] | undefined;
  onBusy: (isBusy: boolean) => void;
}

function BillForm({ order, corrected, seller, typed, onType, onBusy, onClose }: BillFormProps) {
  const lines: readonly Priced[] = corrected?.lines ?? order.lines;
  const start = draftFrom(lines, seller, corrected);
  const draft = withTyped(start, typed);
  const filled = SELLER_PARTS.filter((part) => draft[part]);
  const [isOpen, setIsOpen] = useState(filled.length === 0);
  const [made, setMade] = useState<string | null>(null);
  /** The bill that somebody else made first. "" when only that is known. */
  const [taken, setTaken] = useState<string | null>(null);
  const client = useQueryClient();
  const save = useSubmit({
    send: () =>
      api("post", "/api/v1/orders/{order_id}/bills", {
        path: { order_id: order.id },
        body: billFrom(lines, draft, order.bills.length),
      }),
    onSuccess: (bill) => {
      client.setQueryData(billQuery(bill.id).queryKey, bill);
      void client.invalidateQueries();
      setMade(bill.id);
    },
    onError: async (error) => {
      if (SELLER_PARTS.some((part) => problemsOf(error).has(part))) setIsOpen(true);
      if (!isApiError(error, "stale_version")) return;
      const now = await client.query({ ...orderQuery(order.id), staleTime: 0 }).catch(() => null);
      void client.invalidateQueries({ queryKey: ORDERS_KEY });
      setTaken(now?.bills.at(-1)?.id ?? "");
      moveFocus(TAKEN_ID);
    },
  });
  const check = useOrderCheck(order.id, save.error, ({ bills }) => {
    const newest = bills.at(-1);
    if (!newest || bills.length <= order.bills.length) return false;
    void client.invalidateQueries();
    setMade(newest.id);
    return true;
  });
  const isBusy = save.isBusy || check.isChecking;
  useEffect(() => onBusy(isBusy), [isBusy, onBusy]);
  // Not in `onSuccess`: that also runs for someone who left, and would pull them back.
  useEffect(() => {
    if (made) navigate(href("/bills/:id", { id: made }));
  }, [made]);

  const problems = problemsOf(save.error);
  const fields = useFirstProblem(save.error, check.result);
  const beside = [...lines.map((_, index) => `prices.${index}.price`), ...CHARGES, ...SELLER_PARTS];
  const isHidden =
    taken !== null ||
    check.isUnknown ||
    check.result === "not_saved" ||
    isAllBeside(save.error, beside);
  const field = (name: Exclude<keyof BillDraft, "prices">) => ({
    value: draft[name],
    onChange: (value: string) => onType({ ...typed, [name]: value }),
    problem: problemOf(problems, name),
    autoComplete: "off",
  });
  const amount = { inputMode: "decimal", maxLength: LONGEST_AMOUNT, autoComplete: "off" } as const;
  const unpriced = lines.filter(({ price_paise }) => price_paise === null).length;
  return (
    <Form
      error={isHidden ? null : save.error}
      onSubmit={() => {
        if (!check.isUnknown && taken === null && !made) save.submit();
      }}
    >
      <CheckNotice check={check} />
      {taken !== null && (
        <div id={TAKEN_ID} tabIndex={-1}>
          <Notice tone="attention">
            <p>{words.somebodyElse}</p>
            {taken && (
              <Link className="text-link" href={href("/bills/:id", { id: taken })}>
                {words.openThat}
              </Link>
            )}
          </Notice>
        </div>
      )}
      <p className="muted wraps">
        {corrected ? (
          words.introCorrected(corrected.number)
        ) : (
          <PlainText text={words.introNew(order.contact_name)} />
        )}
      </p>
      {unpriced > 0 && <Notice>{words.noPrice(unpriced)}</Notice>}
      {!corrected && !seller && <Notice>{words.sellerFailed}</Notice>}
      {order.contact_id && isUnnamed(order.contact_name) && (
        <Notice>
          <p>{words.noName(order.contact_name)}</p>
          <Link
            className="text-link"
            href={urlOf("/contacts", { query: { id: order.contact_id } })}
          >
            {words.toContact}
          </Link>
        </Notice>
      )}
      <div className="field-group wide-fields" ref={fields}>
        <ul className="bill-lines">
          {lines.map(({ product_id: product, product_name: name, quantity, unit }, index) => (
            <li key={product}>
              <p>
                <strong>
                  <PlainText text={name} />
                </strong>
                <span className="muted block">{formatAmount(quantity, unit)}</span>
              </p>
              <TextField
                label={words.price(unit)}
                aria-label={words.priceOf(name, unit)}
                hint={index === 0 ? words.priceHint : undefined}
                problem={problemOf(problems, `prices.${index}.price`)}
                {...amount}
                required
                value={draft.prices[product] ?? ""}
                onChange={(value) =>
                  onType({ ...typed, prices: { ...typed.prices, [product]: value } })
                }
              />
            </li>
          ))}
        </ul>
        <TextField
          label={words.delivery}
          hint={words.deliveryHint}
          {...field("delivery")}
          {...amount}
        />
        <TextField
          label={words.discount}
          hint={words.discountHint}
          {...field("discount")}
          {...amount}
        />
        <TextArea
          label={words.note}
          hint={words.noteHint}
          className="two-rows"
          rows={2}
          maxLength={200}
          {...field("note")}
        />
        <details open={isOpen} onToggle={({ currentTarget }) => setIsOpen(currentTarget.open)}>
          <summary>
            {filled.length > 0
              ? words.businessWith(filled.map((part) => words.parts[part]))
              : words.business}
          </summary>
          <div className="field-group">
            <TextField label={words.address} maxLength={500} {...field("seller_address")} />
            <TextField label={words.phone} type="tel" maxLength={20} {...field("seller_phone")} />
            <TextField
              label={words.gstin}
              hint={words.gstinHint}
              maxLength={15}
              autoCapitalize="characters"
              {...field("seller_gstin")}
            />
            <p className="muted small">
              {SELLER_PARTS.some((part) => start[part]) ? words.fromLast : words.forNext}
            </p>
          </div>
        </details>
      </div>
      <Estimate lines={lines} draft={draft} />
      <p className="muted small">
        {order.stage !== "handed_over" && `${words.dispatchLater} `}
        {words.noGst}
      </p>
      <div className="actions">
        <Button isBusy={isBusy} onClick={onClose}>
          {strings.common.cancel}
        </Button>
        {taken === null && (
          <SendButton
            label={corrected ? words.sendCorrected : words.send}
            busyLabel={words.sending}
            isBusy={save.isBusy || made !== null}
            check={check}
          />
        )}
      </div>
    </Form>
  );
}

function Estimate({ lines, draft }: { lines: readonly Priced[]; draft: BillDraft }) {
  const { prices, delivery, discount } = draft;
  const estimate = estimateOf({
    lines: lines.map(({ product_id, quantity }) => ({
      quantity,
      price: prices[product_id] ?? "",
    })),
    delivery,
    discount,
  });
  if (typeof estimate === "string") return <p className="muted">{words.noEstimate[estimate]}</p>;
  return (
    <p className="estimate">
      <span>{words.estimate}</span>
      <strong className="bill-figure">{formatPaise(estimate)}</strong>
    </p>
  );
}
