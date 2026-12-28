import type { Schemas } from "../../api/client.ts";
import { inField } from "../../format.ts";

type Seller = Schemas["SellerDetails"];
export type SellerPart = keyof Seller;

/** A line of an order, or of the bill that is corrected. */
export interface Priced {
  product_id: string;
  product_name: string;
  quantity: number;
  unit: string;
  price_paise: number | null;
}

/** The form's own texts. */
export interface BillDraft {
  /** By product. */
  prices: Readonly<Record<string, string>>;
  delivery: string;
  discount: string;
  note: string;
  seller_address: string;
  seller_phone: string;
  seller_gstin: string;
}

/** Only what somebody typed, so that the rest can still follow what the server says. */
export type Typed = Partial<BillDraft>;

/** A price nobody has set stays empty: 0 would look like a decision. */
export function draftFrom(
  lines: readonly Priced[],
  seller: Seller | undefined,
  corrected: Schemas["BillDetail"] | null,
): BillDraft {
  const own = corrected ?? seller;
  const amount = (paise: number | undefined) => (paise ? inField(paise) : "");
  return {
    prices: Object.fromEntries(
      lines.map(({ product_id, price_paise }) => [product_id, amount(price_paise ?? undefined)]),
    ),
    delivery: amount(corrected?.delivery_paise),
    discount: amount(corrected?.discount_paise),
    note: corrected?.note ?? "",
    seller_address: own?.seller_address ?? "",
    seller_phone: own?.seller_phone ?? "",
    seller_gstin: own?.seller_gstin ?? "",
  };
}

export function withTyped(start: BillDraft, typed: Typed): BillDraft {
  return { ...start, ...typed, prices: { ...start.prices, ...typed.prices } };
}

/** As typed: the server reads the amounts. The lines keep their order, which its reasons count by. */
export function billFrom(
  lines: readonly Priced[],
  draft: BillDraft,
  seenBills: number,
): Schemas["NewBill"] {
  return {
    prices: lines.map(({ product_id }) => ({ product_id, price: draft.prices[product_id] ?? "" })),
    delivery: draft.delivery.trim() || "0",
    discount: draft.discount.trim() || "0",
    // The server takes one line only.
    note: draft.note.replace(/\s*\n\s*/g, " ").trim() || null,
    seller_address: draft.seller_address.trim() || null,
    seller_phone: draft.seller_phone.trim() || null,
    seller_gstin: draft.seller_gstin.trim() || null,
    seen_bills: seenBills,
  };
}

/** The server stands a number in for a customer without a saved name. */
export function isUnnamed(customer: string): boolean {
  return /\bnumber ending \d{4}\)?$/i.test(customer);
}

/** Browsers name a saved PDF after the tab. Some characters cannot be in a file's name. */
export function fileNameOf(bill: Pick<Schemas["BillDetail"], "number" | "customer">): string {
  const name = `Bill ${bill.number} ${bill.customer}`
    .replaceAll("/", "-")
    .replace(/[\\:*?"<>|]/g, "")
    .replace(/\s+/g, " ");
  return Array.from(name).slice(0, 80).join("").trim();
}
