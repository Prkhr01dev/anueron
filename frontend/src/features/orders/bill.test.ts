import assert from "node:assert/strict";
import { test } from "node:test";
import type { Schemas } from "../../api/client.ts";
import { billFrom, draftFrom, fileNameOf, isUnnamed, withTyped } from "./billDraft.ts";
import { whatsAppAddress, whatsAppText } from "./whatsAppText.ts";

const LINE = { product_id: "dal", product_name: "Dal & rice #1", quantity: 50, unit: "kg" };
const BILL: Schemas["BillDetail"] = {
  id: "bill",
  number: "2026-27/0014",
  // Already the 29th in India.
  created_at: "2026-12-28T20:00:00Z",
  total_paise: 725_000,
  seller_address: "Unit 2, Pune",
  seller_phone: "020 0000 0000",
  seller_gstin: null,
  order_id: "order",
  seller: "Example Traders",
  customer: "Asha Stores",
  address: "Gali 4, Kanpur",
  created_by: "Asha",
  is_replaced: false,
  lines: [{ ...LINE, price_paise: 14_200, amount_paise: 710_000 }],
  goods_paise: 710_000,
  discount_paise: 10_000,
  delivery_paise: 25_000,
  note: "Return the bags",
  dispatch: {
    way: "vehicle",
    vehicle: "Tata Ace",
    vehicle_number: "MH 12 AB 1234",
    driver: "Ramesh",
    supervisor: "Sunita",
    set_by: "Asha",
    created_at: "2026-12-28T10:00:00Z",
  },
};

test("the message says what counts, in English and in Hindi", () => {
  assert.deepEqual(whatsAppText(BILL, "en").split("\n"), [
    "Hello, this is Example Traders.",
    "Bill 2026-27/0014, 29 Dec 2026",
    "- Dal & rice #1: 50 kg",
    "Discount: ₹100.00",
    "Delivery charge: ₹250.00",
    "Total: ₹7,250.00",
    "Vehicle number: MH 12 AB 1234",
    "This is not a GST tax invoice.",
    "Simulated respondents",
  ]);
  assert.match(whatsAppText(BILL, "hi"), /^नमस्ते, Example Traders की ओर से।\nबिल 2026-27\/0014/);
  assert.match(whatsAppText(BILL, "hi"), /\nकुल: ₹7,250\.00\nगाड़ी नंबर: MH 12 AB 1234\n/);
});

test("no name of a customer or driver, and no address, goes into the web address", () => {
  const private_ = ["Asha", "Kanpur", "Ramesh", "Sunita", "Return the bags", "020 0000"];
  for (const language of ["en", "hi"] as const) {
    const address = whatsAppAddress(whatsAppText(BILL, language));
    const text = decodeURIComponent(address.replace("https://wa.me/?text=", ""));
    assert.equal(text, whatsAppText(BILL, language));
    assert.doesNotMatch(address.slice(8), /[#&\s₹]/);
    assert.deepEqual(
      private_.filter((each) => text.includes(each)),
      [],
    );
  }
});

test("the message leaves out what there is not, and shortens a long bill", () => {
  const lines = Array.from({ length: 40 }, (_, index) => ({
    ...LINE,
    product_id: String(index),
    price_paise: 1,
    amount_paise: 50,
  }));
  const bill = { ...BILL, lines, discount_paise: 0, delivery_paise: 0, dispatch: null };
  const text = whatsAppText(bill, "en");
  assert.equal(text.match(/^- Dal/gm)?.length, 15);
  assert.match(text, /\n- and 25 more items\nTotal: /);
  assert.doesNotMatch(text, /Discount|Delivery|Vehicle|Collected/);
  const collected = { way: "collected", supervisor: "Sunita", set_by: "", created_at: "" } as const;
  assert.match(whatsAppText({ ...bill, dispatch: collected }, "hi"), /\nग्राहक ने खुद लिया।\n/);
});

const SELLER = { seller_address: "Unit 2, Pune", seller_phone: null, seller_gstin: null };
const ORDERED = [
  { ...LINE, price_paise: 1_250 },
  { ...LINE, product_id: "rice", price_paise: null },
];

test("a first bill starts with the catalogue and the last business details", () => {
  const draft = draftFrom(ORDERED, SELLER, null);
  // No price is an empty field, never 0.
  assert.deepEqual(draft.prices, { dal: "12.50", rice: "" });
  assert.equal(draft.seller_address, "Unit 2, Pune");
  assert.deepEqual([draft.delivery, draft.discount, draft.note], ["", "", ""]);
});

test("a corrected bill starts with everything on the one it replaces", () => {
  const draft = draftFrom(BILL.lines, undefined, BILL);
  assert.deepEqual(draft, {
    prices: { dal: "142" },
    delivery: "250",
    discount: "100",
    note: "Return the bags",
    seller_address: "Unit 2, Pune",
    seller_phone: "020 0000 0000",
    seller_gstin: "",
  });
});

test("what was typed stays over what the form starts with", () => {
  const draft = withTyped(draftFrom(ORDERED, SELLER, null), {
    prices: { rice: "10" },
    seller_address: "",
    note: " Two\nlines ",
  });
  assert.deepEqual(billFrom(ORDERED, draft, 1), {
    prices: [
      { product_id: "dal", price: "12.50" },
      { product_id: "rice", price: "10" },
    ],
    delivery: "0",
    discount: "0",
    note: "Two lines",
    seller_address: null,
    seller_phone: null,
    seller_gstin: null,
    seen_bills: 1,
  });
});

test("a saved PDF has a name that every computer takes", () => {
  assert.equal(fileNameOf(BILL), "Bill 2026-27-0014 Asha Stores");
  const long = fileNameOf({ ...BILL, customer: `A/B: "${"श्री ".repeat(40)}"` });
  assert.doesNotMatch(long, /[\\/:*?"<>|]/);
  assert.ok(Array.from(long).length <= 80);
});

test("a customer without a saved name is told apart", () => {
  assert.ok(isUnnamed("Number ending 5678"));
  assert.ok(isUnnamed("Asha (number ending 5678)"));
  assert.ok(!isUnnamed("Asha Stores"));
});
