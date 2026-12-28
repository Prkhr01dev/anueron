/** The server's limit for one amount, as in `backend/app/core/money.py`. */
const MOST_PAISE = 100_000_000;
const WRITTEN = /^(?:₹|rs\.?|inr)?[ \t]*(\d+|\d{1,3}(?:,\d{2,3})*,\d{3})(?:\.(\d{1,2}))?$/i;

/** ₹450.50 as whole paise, read as the server reads it. Null when it would refuse it. */
export function paiseFrom(written: string): number | null {
  const [, rupees, part = ""] = WRITTEN.exec(written.trim()) ?? [];
  if (rupees === undefined) return null;
  const paise = Number(rupees.replaceAll(",", "") + part.padEnd(2, "0"));
  return paise <= MOST_PAISE ? paise : null;
}

interface Written {
  lines: readonly { quantity: number; price: string }[];
  /** Empty when there is none. */
  delivery: string;
  discount: string;
}

/** Why there is no total yet: no price, an amount that cannot be read, or too much taken off. */
export type NoEstimate = "price" | "amount" | "discount";

/** Only for checking before the bill is made: what counts is what the server works out. */
export function estimateOf({ lines, delivery, discount }: Written): number | NoEstimate {
  if (lines.some(({ price }) => !price.trim())) return "price";
  let goods = 0;
  for (const { quantity, price } of lines) {
    const paise = paiseFrom(price);
    if (!paise) return "amount";
    goods += quantity * paise;
  }
  const added = paiseFrom(delivery.trim() || "0");
  const off = paiseFrom(discount.trim() || "0");
  if (added === null || off === null) return "amount";
  return off > goods ? "discount" : goods - off + added;
}
