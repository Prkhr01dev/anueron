import type { Schemas } from "../api/client.ts";
import { counted } from "./counted.ts";

const reasons: Record<Schemas["StockReason"], string> = {
  opening_stock: "Opening stock",
  order: "Approved order",
  adjustment: "Adjustment",
};

export const products = {
  title: "Stock",
  intro: "Orders lower stock only after approval. Open a product to add what arrived.",
  empty: {
    title: "No products yet",
    text: "An owner can import them from an Excel, CSV or PDF file.",
  },
  emptyForOwner: "Bring your stock list as an Excel, CSV or PDF file. You check every row first.",
  someOf: (count: number) => (count === 1 ? "1 product" : `${count} products`),
  noMatch: "No products match",
  show: "Show",
  tabs: [
    { value: "", label: "All products" },
    { value: "in", label: "In stock" },
    { value: "out", label: "Out of stock" },
  ],
  search: "Product or other name",
  product: "Product",
  aliases: "Also called",
  state: "State",
  left: "Quantity left",
  runsOut: "Runs out soon",
  inStock: "In stock",
  outOfStock: "Out of stock",
  needsStock: {
    title: "Needs stock",
    none: "None left",
    left: (amount: string) => `${amount} left`,
    allEmpty: (count: number) => `See all ${count} out of stock`,
    allSoon: (count: number) => `See all ${count} that run out soon`,
    someSoon: (shown: number, count: number) =>
      `See the first ${shown} of ${count} that run out soon`,
    add: (name: string) => `Add stock: ${name}`,
  },
  history: "Stock history",
  noHistory: "No stock movements yet.",
  byHand: "Added by hand",
  price: {
    title: "Price",
    each: (amount: string, unit: string) => `${amount} for one ${unit}`,
    none: "No price yet. The agent says that the manager will tell it.",
    label: (unit: string) => `Price for one ${unit}, in ₹`,
    hint: "The agent says this price when a caller asks. Leave it empty to remove it.",
    save: "Save price",
    saved: (name: string) => `The price of ${name} is saved.`,
  },
  arrival: {
    title: "Add stock",
    label: (unit: string) => `How many ${unit} arrived?`,
    hint: "Added to what is in stock now. It cannot be taken back.",
    add: "Add stock",
    added: (count: number, unit: string, name: string) => `Added ${count} ${unit} of ${name}.`,
  },
  waiting: {
    title: "Waiting for an answer",
    nobody: "Nobody has an open order for this.",
    testCall: "Test call",
    mayNotCall: "May not be called",
    howManyOpen: "Quantity open",
    notYet: "Add the stock when it arrives. Then you can call them back from here.",
    callHint:
      "You see the plan first, and nobody is called until you start it. Their first request stays in Approvals until you decide it.",
    askOwner: "An owner can call them back from here.",
    noneCallable:
      "No AI call is possible: they did not agree to one, asked us to stop, or it was a test call.",
    call: (count: number) => `Plan calls to ${counted(count, "person", "people")}`,
    oneRun: (listed: number, all: number) =>
      `One run takes ${listed} people. ${all} wait and may be called.`,
    /** Spoken after the opening line. The owner can change it before anyone is called. */
    message: (name: string) => ({
      "hi-IN": `आपने ${name} के लिए पूछा था, वह अब स्टॉक में आ गया है।`,
      "en-IN": `You asked for ${name}, and it is back in stock.`,
    }),
  },
  reasons,
  import: "Import products",
  viewAll: "View stock",
  importIntro: "You check every row before anything is saved.",
  importRules:
    "An import only adds products. A row is left out if its name or an alias is already saved.",
  importHint:
    "It needs a column of product names. Units, stock, prices and other names are read too. Up to 500 rows and 2 MB.",
};
