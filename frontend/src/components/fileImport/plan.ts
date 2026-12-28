import type { Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";

export type Kind = Schemas["FileKind"];
export type FieldName = keyof typeof strings.files.fields;
export type Values = Partial<Record<FieldName, string>>;

/** The same fields as `ContactRow` and `ProductRow` in the backend. */
const FIELDS: Record<Kind, readonly FieldName[]> = {
  contacts: [
    ...(["name", "phone", "kind", "language"] as const),
    ...(["consent_calling", "consent_whatsapp", "consent_date", "consent_method"] as const),
  ],
  products: ["name", "unit", "stock", "price", "aliases"],
};
/** Without a column for it there is nothing to import. */
const KEY = { contacts: "phone", products: "name" } as const;
/** Needed too, but one answer can hold for the whole file. */
const SHARED: Record<Kind, readonly FieldName[]> = {
  contacts: ["kind"],
  products: ["unit", "stock"],
};

/** What makes a "yes" a consent. */
const PROOF: readonly FieldName[] = ["consent_date", "consent_method"];
const SOUNDS_LIKE_CONSENT = /whats\s*app|consent|agree|permission|opt.?in|ai call|सहमति|अनुमति/i;
const IS_NUMBER = /^[\d ().+/-]{7,}$/;

export interface Consent {
  calls: boolean;
  whatsapp: boolean;
  date: string;
  method: string;
}

/** Everything a person decided about one file. */
export interface Choices {
  /** For each column, in order. No field is there twice. */
  fields: readonly (FieldName | null)[];
  forAll: Values;
  /** By row number. */
  edits: ReadonlyMap<number, Values>;
  leftOut: ReadonlySet<number>;
  consent: Consent;
}

export function firstChoices(kind: Kind, reading: Schemas["FileReading"]): Choices {
  return {
    fields: reading.columns.map(({ field }) => FIELDS[kind].find((it) => it === field) ?? null),
    forAll: {},
    edits: new Map(),
    leftOut: new Set(),
    // Never filled in from the file or a model: a person says it, or nobody does.
    consent: { calls: false, whatsapp: false, date: "", method: "" },
  };
}

/** Gives a column its field. Another column that had it is left out. */
export function match(
  fields: Choices["fields"],
  index: number,
  field: FieldName | null,
): Choices["fields"] {
  return fields.map((old, at) => (at === index ? field : old === field ? null : old));
}

export function fieldsOf(kind: Kind): readonly FieldName[] {
  return FIELDS[kind];
}

export function missingKey(kind: Kind, { fields }: Choices): "phone" | "name" | null {
  return fields.includes(KEY[kind]) ? null : KEY[kind];
}

export function askedForAll(kind: Kind, { fields }: Choices): readonly FieldName[] {
  return SHARED[kind].filter((field) => !fields.includes(field));
}

/** Only when the file has no word on consent. Otherwise each row speaks for itself. */
export function asksConsent(kind: Kind, { fields }: Choices): boolean {
  return (
    kind === "contacts" &&
    !fields.includes("consent_calling") &&
    !fields.includes("consent_whatsapp")
  );
}

/** A column says who agreed but not when or how. A "yes" without both is no consent. */
export function askedAboutConsent(kind: Kind, choices: Choices): readonly FieldName[] {
  if (kind !== "contacts" || asksConsent(kind, choices)) return [];
  return PROOF.filter((field) => !choices.fields.includes(field));
}

/** Columns with something in them that nobody has given a meaning, by their place in the file. */
export function unusedColumns(
  { columns, rows }: Pick<Schemas["FileReading"], "columns" | "rows">,
  { fields }: Choices,
): readonly number[] {
  return columns.flatMap((_, at) =>
    fields[at] === null && rows.some(({ cells }) => cells[at]) ? [at] : [],
  );
}

/**
 * The unused column whose name sounds like consent, so that a person is asked what it holds. It is
 * only ever a question: many such columns hold numbers, and nothing is taken from them.
 */
export function maybeConsent(
  reading: Pick<Schemas["FileReading"], "columns" | "rows">,
  choices: Choices,
): number | null {
  const found = unusedColumns(reading, choices).find(
    (at) =>
      SOUNDS_LIKE_CONSENT.test(reading.columns[at]?.name ?? "") &&
      !reading.rows.every(({ cells }) => !cells[at] || IS_NUMBER.test(cells[at])),
  );
  return found ?? null;
}

export function isConsentIncomplete(kind: Kind, choices: Choices): boolean {
  const { calls, whatsapp, date, method } = choices.consent;
  return asksConsent(kind, choices) && (calls || whatsapp) && !(date && method.trim());
}

/**
 * A row's own edits after its dialog: what was changed there, now or earlier. A field that nobody
 * touched keeps following the file and the answers for all.
 */
export function editsAfter(earlier: Values | undefined, shown: Values, saved: Values): Values {
  const edits: Values = { ...earlier };
  for (const field of Object.keys(saved) as FieldName[]) {
    if (saved[field] !== (shown[field] ?? "")) edits[field] = saved[field] ?? "";
  }
  return edits;
}

/** What would be saved for one row: its cells, then the answers for all, then its own edits. */
export function valuesOf(kind: Kind, { row, cells }: Schemas["ReadRow"], choices: Choices): Values {
  const values: Values = {};
  choices.fields.forEach((field, index) => {
    if (field) values[field] = cells[index] ?? "";
  });
  for (const field of [...askedForAll(kind, choices), ...askedAboutConsent(kind, choices)])
    values[field] = choices.forAll[field] ?? "";
  const edits = choices.edits.get(row) ?? {};
  const isAsked = asksConsent(kind, choices);
  for (const field of FIELDS[kind]) {
    // Once one statement is asked for everyone, a row's own words on consent are out with the column.
    if (isAsked && field.startsWith("consent_")) continue;
    if (edits[field] !== undefined) values[field] = edits[field];
  }
  const { calls, whatsapp, date, method } = choices.consent;
  // Half a statement is none yet. It must not make the rows look wrong, and nothing is saved
  // until it is whole.
  if (isAsked && (calls || whatsapp) && !isConsentIncomplete(kind, choices)) {
    if (calls) values.consent_calling = "yes";
    if (whatsapp) values.consent_whatsapp = "yes";
    values.consent_date ||= date;
    values.consent_method ||= method;
  }
  return values;
}

/** What the server takes for a phone number in the text of a contact: `without_phone`. */
const PHONE_IN_CONTACT = /\+?(?:\d[ ().+/-]*){9,}\d/g;
/** Only an Indian mobile number. A longer one in a product file is a barcode. */
const PHONE_IN_PRODUCT = /(?<!\d)(?:\+?91[ -]?|0)?[6-9](?:[ -]?\d){9}(?!\d)/g;

/**
 * A cell as the page may show it: the last 4 digits of a phone number, in whatever column it
 * stands. In full it is only in the field where a person corrects it.
 */
export function masked(kind: Kind, field: FieldName | null, cell: string): string {
  const last = (text: string) => strings.contacts.phone(text.replace(/\D/g, "").slice(-4));
  if (field === "phone" && cell.replace(/\D/g, "").length >= 4) return last(cell);
  return cell.replace(kind === "contacts" ? PHONE_IN_CONTACT : PHONE_IN_PRODUCT, last);
}

/** The server names fields as the API does. People know them by the names on this page. */
export function explain(reason: string): string {
  const { fields } = strings.files;
  const nameOf = (field: string) =>
    Object.hasOwn(fields, field) ? fields[field as FieldName] : field;
  return reason
    .replace(/(^|; )(\w+)(?=: )/g, (_, start: string, field: string) => start + nameOf(field))
    .replace(/\bconsent_\w+/g, nameOf);
}
