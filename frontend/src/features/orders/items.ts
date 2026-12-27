import type { Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";

const SHOWN = 3;

/** An order in a list: its first items, and how many more there are. */
export function itemsOf({ lines }: Schemas["OrderDetail"]): string {
  const items = lines
    .slice(0, SHOWN)
    .map((line) => strings.orders.item(line.product_name, line.quantity, line.unit));
  const left = lines.length - items.length;
  return [...items, ...(left > 0 ? [strings.orders.more(left)] : [])].join("; ");
}
