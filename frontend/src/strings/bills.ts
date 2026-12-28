import type { Schemas } from "../api/client.ts";
import { counted } from "./counted.ts";

export type MessageLanguage = "en" | "hi";

/** What the customer reads. Only these words are also in Hindi. */
export interface MessageWords {
  hello: (seller: string) => string;
  bill: (number: string, day: string) => string;
  item: (name: string, amount: string) => string;
  more: (count: number) => string;
  discount: (amount: string) => string;
  delivery: (amount: string) => string;
  total: (amount: string) => string;
  vehicle: (number: string) => string;
  collected: string;
  noInvoice: string;
}

const message: Record<MessageLanguage, MessageWords> = {
  en: {
    hello: (seller) => `Hello, this is ${seller}.`,
    bill: (number, day) => `Bill ${number}, ${day}`,
    item: (name, amount) => `- ${name}: ${amount}`,
    more: (count) => `- and ${counted(count, "more item", "more items")}`,
    discount: (amount) => `Discount: ${amount}`,
    delivery: (amount) => `Delivery charge: ${amount}`,
    total: (amount) => `Total: ${amount}`,
    vehicle: (number) => `Vehicle number: ${number}`,
    collected: "Collected by the customer.",
    noInvoice: "This is not a GST tax invoice.",
  },
  hi: {
    hello: (seller) => `नमस्ते, ${seller} की ओर से।`,
    bill: (number, day) => `बिल ${number}, ${day}`,
    item: (name, amount) => `- ${name}: ${amount}`,
    more: (count) => `- और ${count} सामान`,
    discount: (amount) => `छूट: ${amount}`,
    delivery: (amount) => `डिलीवरी शुल्क: ${amount}`,
    total: (amount) => `कुल: ${amount}`,
    vehicle: (number) => `गाड़ी नंबर: ${number}`,
    collected: "ग्राहक ने खुद लिया।",
    noInvoice: "यह GST टैक्स इनवॉइस नहीं है।",
  },
};

export const bills = {
  bill: "Bill",
  titled: (number: string) => `Bill ${number}`,

  none: "No bill yet.",
  make: "Make a bill",
  open: "Open the bill",
  replacedOnes: (count: number) => counted(count, "replaced bill", "replaced bills"),
  replaced: "Replaced",

  form: {
    make: "Make a bill",
    correct: "Correct the bill",
    introNew: (who: string) => `For ${who}. Check each price before you make it.`,
    introCorrected: (number: string) =>
      `This makes a new bill with a new number. ${number} stays readable as replaced.`,
    noPrice: (count: number) =>
      count === 1
        ? "1 item has no price in the catalogue. Type its price."
        : `${count} items have no price in the catalogue. Type their price.`,
    noName: (shown: string) =>
      `This customer has no saved name. The bill will show “${shown}”. Save the name first if you want it on the bill.`,
    toContact: "Open the contact",
    prices: "Prices",
    price: (unit: string) => `Price for one ${unit}, in ₹`,
    priceOf: (name: string, unit: string) => `${name}: price for one ${unit}, in ₹`,
    priceHint: "Only for this bill. The catalogue keeps its price.",
    delivery: "Delivery charge, in ₹ (optional)",
    deliveryHint: "Once for the whole order. Leave it empty if there is none.",
    discount: "Discount, in ₹ (optional)",
    discountHint: "Taken off the goods, not off the delivery charge.",
    note: "Note on the bill (optional)",
    noteHint: "Printed on the bill. Do not write anything private about the customer here.",
    business: "Your business on the bill",
    businessWith: (parts: readonly string[]) => `Your business on the bill: ${parts.join(", ")}`,
    parts: {
      seller_address: "address",
      seller_phone: "phone",
      seller_gstin: "GSTIN",
    } satisfies Record<keyof Schemas["SellerDetails"], string>,
    address: "Business address (optional)",
    phone: "Business phone (optional)",
    gstin: "GSTIN (optional)",
    gstinHint: "15 letters and digits",
    fromLast: "Filled in from your last bill. Change it here for this bill and the next ones.",
    forNext: "The next bill starts with what you type here.",
    sellerFailed:
      "Your business details could not be loaded. Type them, or close this and try again.",
    estimate: "Estimated total, to check",
    noEstimate: {
      price: "Estimated total: type every price first.",
      amount: "Estimated total: an amount cannot be read.",
      discount: "Estimated total: the discount is more than the goods cost.",
    },
    dispatchLater:
      "The vehicle number and driver appear on the bill once the order is handed over.",
    noGst: "No GST is worked out.",
    send: "Make the bill",
    sendCorrected: "Make a corrected bill",
    sending: "Making",
    somebodyElse: "Somebody else made a bill for this order a moment ago. Yours was not made.",
    openThat: "Open that bill",
  },

  print: "Print or save as PDF",
  printHint: "To keep a file, choose “Save as PDF” in the print window.",
  cannotPrint: "This browser cannot print. Open this page in Chrome or Safari.",
  madeBy: (who: string, when: string) => `Made by ${who}, ${when}`,
  replacedBy: (number: string) => `This bill was replaced by ${number}.`,
  wasReplaced: "This bill was replaced.",
  openNew: "Open the new bill",
  orderFailed: "The order could not be loaded, so the bill cannot be corrected now.",

  sheet: {
    phone: (number: string) => `Phone ${number}`,
    gstin: (number: string) => `GSTIN ${number}`,
    replacedBy: (number: string) => `Replaced by ${number}`,
    billTo: "Bill to",
    number: "Bill number",
    date: "Date",
    item: "Item",
    quantity: "Quantity",
    unit: "Unit",
    price: "Price",
    amount: "Amount",
    times: (quantity: string, price: string) => `${quantity} × ${price}`,
    goods: "Goods",
    discount: "Discount",
    off: (amount: string) => `−${amount}`,
    delivery: "Delivery charge",
    total: "Total",
    vehicle: "Vehicle number",
    driver: "Driver",
    collected: message.en.collected,
    note: "Note",
    forSeller: (seller: string) => `For ${seller}`,
    signature: "Signature",
    noInvoice: message.en.noInvoice,
  },

  whatsApp: {
    title: "Send on WhatsApp",
    language: "Language of the message",
    languages: { en: "English", hi: "Hindi" } satisfies Record<MessageLanguage, string>,
    explanation:
      "WhatsApp opens with this text. You choose the chat and send it there. Anueron does not see whether you sent it.",
    attach:
      "The bill itself is not in the message. Save it as PDF first, then attach it in the chat.",
    open: "Open WhatsApp",
    copy: "Copy the text",
    copied: "Copied",
    copyFailed: "The browser did not allow copying. Select the text and copy it.",
    message,
  },
};
