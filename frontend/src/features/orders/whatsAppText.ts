import type { Schemas } from "../../api/client.ts";
import { formatAmount, formatDate, formatPaise, todayInIndia } from "../../format.ts";
import type { MessageLanguage } from "../../strings/bills.ts";
import { strings } from "../../strings/index.ts";

/** A very long address may be cut. */
const MOST_ITEMS = 15;

/**
 * What a person sends from their own WhatsApp. It becomes part of a web address, so it never holds
 * the name or address of the customer, the name of the driver, or the note (SECURITY).
 */
export function whatsAppText(bill: Schemas["BillDetail"], language: MessageLanguage): string {
  const words = strings.bills.whatsApp.message[language];
  const { lines, dispatch, discount_paise: discount, delivery_paise: delivery } = bill;
  const left = lines.length - MOST_ITEMS;
  return [
    words.hello(bill.seller),
    words.bill(bill.number, formatDate(todayInIndia(new Date(bill.created_at)))),
    ...lines
      .slice(0, MOST_ITEMS)
      .map((line) => words.item(line.product_name, formatAmount(line.quantity, line.unit))),
    left > 0 && words.more(left),
    discount > 0 && words.discount(formatPaise(discount)),
    delivery > 0 && words.delivery(formatPaise(delivery)),
    words.total(formatPaise(bill.total_paise)),
    dispatch?.way === "collected" && words.collected,
    dispatch?.vehicle_number && words.vehicle(dispatch.vehicle_number),
    words.noInvoice,
    strings.shell.simulated,
  ]
    .filter(Boolean)
    .join("\n");
}

/** Without a number: the person chooses the chat in WhatsApp. */
export function whatsAppAddress(text: string): string {
  return `https://wa.me/?text=${encodeURIComponent(text)}`;
}
