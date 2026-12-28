import assert from "node:assert/strict";
import { test } from "node:test";
import {
  askedAboutConsent,
  asksConsent,
  editsAfter,
  explain,
  firstChoices,
  isConsentIncomplete,
  masked,
  match,
  maybeConsent,
  missingKey,
  unusedColumns,
  valuesOf,
  type Choices,
} from "./plan.ts";

const row = { row: 2, cells: ["Asha", "9999999999"] };

function choices(changes: Partial<Choices> = {}): Choices {
  const reading = {
    kind: "contacts" as const,
    columns: [
      { name: "Shop", field: "name", how: "name" as const },
      { name: "Mobile", field: "phone", how: "name" as const },
    ],
    rows: [row],
    errors: [],
    notes: [],
    unread_reason: null,
  };
  return { ...firstChoices("contacts", reading), ...changes };
}

test("a field belongs to one column only", () => {
  assert.deepEqual(match(["name", null, "phone"], 1, "name"), [null, "name", "phone"]);
  assert.deepEqual(match(["name", null, null], 0, null), [null, null, null]);
});

test("a row's own edit wins over the file and over the answer for all", () => {
  const edited = choices({
    forAll: { kind: "shop" },
    edits: new Map([[2, { kind: "dealer", name: "Asha Stores" }]]),
  });
  assert.deepEqual(valuesOf("contacts", row, edited), {
    name: "Asha Stores",
    phone: "9999999999",
    kind: "dealer",
  });
  assert.equal(valuesOf("contacts", { ...row, row: 3 }, edited).kind, "shop");
});

test("an edited row keeps following what was not changed in it", () => {
  const before = choices();
  const shown = valuesOf("contacts", row, before);
  // The dialog gives back every field that it showed.
  const saved = { name: "Asha", phone: "8888888888", kind: "", language: "" };
  const edits = new Map([[2, editsAfter(undefined, shown, saved)]]);
  assert.deepEqual(edits.get(2), { phone: "8888888888" });
  const after = valuesOf("contacts", row, choices({ edits, forAll: { kind: "shop" } }));
  assert.deepEqual(after, { name: "Asha", phone: "8888888888", kind: "shop" });
});

test("a second edit of a row keeps the first one", () => {
  const shown = { name: "Asha", phone: "8888888888" };
  const saved = { name: "Asha Stores", phone: "8888888888" };
  assert.deepEqual(editsAfter({ phone: "8888888888" }, shown, saved), {
    name: "Asha Stores",
    phone: "8888888888",
  });
  assert.deepEqual(editsAfter(undefined, shown, { ...shown, name: "" }), { name: "" });
});

test("no consent is left of a column that was taken out", () => {
  const read = { row: 2, cells: ["yes", "9999999999"] };
  const matched = choices({ fields: ["consent_calling", "phone"] });
  const shown = valuesOf("contacts", read, matched);
  const untouched = editsAfter(undefined, shown, { ...shown, name: "Asha" });
  assert.deepEqual(untouched, { name: "Asha" });
  // Not even when the row's own consent had been edited.
  const edits = new Map([
    [2, { ...untouched, consent_calling: "yes", consent_date: "2026-12-01" }],
  ]);
  assert.equal(valuesOf("contacts", read, { ...matched, edits }).consent_calling, "yes");
  const after = valuesOf("contacts", read, choices({ fields: [null, "phone"], edits }));
  assert.deepEqual(after, { name: "Asha", phone: "9999999999", kind: "" });
});

test("nobody has consented until a person says so, with a date and a method", () => {
  assert.equal(valuesOf("contacts", row, choices()).consent_calling, undefined);
  const ticked = choices({ consent: { calls: true, whatsapp: false, date: "", method: " " } });
  assert.equal(isConsentIncomplete("contacts", ticked), true);
  // The rows are checked as they are meanwhile, so none of them is called wrong.
  assert.deepEqual(valuesOf("contacts", row, ticked), valuesOf("contacts", row, choices()));
  const consent = { calls: true, whatsapp: false, date: "2026-12-01", method: "form" };
  const values = valuesOf("contacts", row, choices({ consent }));
  assert.equal(values.consent_calling, "yes");
  assert.equal(values.consent_whatsapp, undefined);
  assert.equal(values.consent_method, "form");
});

test("an answer for all never overrides a consent column of the file", () => {
  const consent = { calls: true, whatsapp: true, date: "2026-12-01", method: "form" };
  const own = choices({ fields: ["consent_calling", "phone"], consent });
  assert.equal(asksConsent("contacts", own), false);
  const values = valuesOf("contacts", { row: 2, cells: ["no", "9999999999"] }, own);
  assert.deepEqual(values, {
    consent_calling: "no",
    phone: "9999999999",
    kind: "",
    consent_date: "",
    consent_method: "",
  });
});

test("a consent column without a date and a way asks for both, and its own ones win", () => {
  const fields = ["consent_calling", "phone"] as const;
  assert.deepEqual(askedAboutConsent("contacts", choices()), []);
  assert.deepEqual(askedAboutConsent("products", choices({ fields })), []);
  assert.deepEqual(askedAboutConsent("contacts", choices({ fields })), [
    "consent_date",
    "consent_method",
  ]);
  const dated = choices({
    fields: [...fields, "consent_date"],
    forAll: { consent_date: "2026-12-01", consent_method: "form" },
  });
  assert.deepEqual(askedAboutConsent("contacts", dated), ["consent_method"]);
  const read = { row: 2, cells: ["yes", "9999999999", "2026-11-30"] };
  const values = valuesOf("contacts", read, dated);
  assert.equal(values.consent_date, "2026-11-30");
  assert.equal(values.consent_method, "form");
});

test("a column that may be about consent is asked about and never used by itself", () => {
  const reading = (name: string, cells: string[]) => ({
    columns: [
      { name: "Mobile", field: "phone", how: "name" as const },
      { name, field: null, how: null },
      { name: "Remark", field: null, how: null },
      { name: "Empty", field: null, how: null },
    ],
    rows: cells.map((cell, at) => ({ row: at + 2, cells: ["9999999999", cell, "old", ""] })),
  });
  const open = choices({ fields: ["phone", null, null, null] });
  const answers = reading("WhatsApp", ["Yes", ""]);
  assert.deepEqual(unusedColumns(answers, open), [1, 2]);
  assert.equal(maybeConsent(answers, open), 1);
  assert.equal(asksConsent("contacts", open), true);
  assert.equal(maybeConsent(reading("WhatsApp", ["98765 43210", ""]), open), null);
  assert.equal(maybeConsent(reading("Group", ["A"]), open), null);
  const chosen = choices({ fields: ["phone", "consent_whatsapp", null, null] });
  assert.equal(maybeConsent(answers, chosen), null);
});

test("the column that everything depends on must be there", () => {
  assert.equal(missingKey("contacts", choices()), null);
  assert.equal(missingKey("contacts", choices({ fields: ["name", null] })), "phone");
});

test("problems use the names on the page", () => {
  assert.equal(
    explain("kind: is required; phone: is wrong"),
    "Type: is required; Phone number: is wrong",
  );
  assert.equal(explain("needs consent_date"), "needs Date of consent");
  assert.equal(explain("is already saved"), "is already saved");
});

void test("only the last 4 digits of a phone number are shown, in whatever column it stands", () => {
  const ending = "Number ending 3210";
  assert.equal(masked("contacts", "phone", "+91 98765-43210"), ending);
  assert.equal(masked("contacts", "phone", "543210"), ending);
  assert.equal(masked("contacts", "phone", "none"), "none");
  assert.equal(masked("contacts", "name", "Asha 98765 43210"), `Asha ${ending}`);
  assert.equal(masked("contacts", null, "+971 50 987 3210"), ending);
  assert.equal(masked("contacts", "consent_date", "2026-12-01"), "2026-12-01");
  assert.equal(masked("products", null, "Ravi, +919876543210"), `Ravi, ${ending}`);
  assert.equal(masked("products", null, "8901234567890"), "8901234567890");
});
