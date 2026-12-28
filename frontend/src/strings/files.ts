import type { Schemas } from "../api/client.ts";

function rows(count: number): string {
  return count === 1 ? "1 row" : `${count} rows`;
}

const MOST_NAMED = 4;

const fields = {
  phone: "Phone number",
  name: "Name",
  kind: "Type",
  language: "Language",
  consent_calling: "Agreed to AI calls",
  consent_whatsapp: "Agreed to WhatsApp",
  consent_date: "Date of consent",
  consent_method: "How they agreed",
  aliases: "Other names",
  unit: "Unit",
  stock: "In stock",
  price: "Price for one, in ₹",
};

const how: Record<Schemas["MatchedBy"], string> = {
  name: "Matched by its name",
  cells: "Holds phone numbers",
  model: "Suggested by AI. Check it.",
};

export const files = {
  steps: ["Choose a file", "Check what we read", "Finish"],
  drop: "Drop an Excel, CSV or PDF file here",
  /** A phone has nothing to drop. */
  pick: "Choose an Excel, CSV or PDF file",
  choose: "Choose a file",
  replace: "Replace file",
  tooLarge: "The file is larger than 2 MB. Remove pictures or split it.",
  unsupported: "That file cannot be read. Choose an Excel, CSV or PDF file.",
  reading: "Reading the file",
  unread: "This file could not be read as a table.",

  fields,
  how,
  whatWeRead: "What we read",
  columnsHint: "Each column of your file, and what Anueron takes it for. Change any that is wrong.",
  leaveColumn: "Leave out",
  example: (text: string) => `For example: ${text}`,
  noExample: "This column is empty.",
  columnsMatched: (used: number, all: number) => `${used} of ${all} columns are used`,
  missing: {
    phone: "Choose which column holds the phone numbers.",
    name: "Choose which column holds the product names.",
  },
  sameForAll: "The same for every row",
  sameForAllHint: "Your file has no column for this.",
  chooseOne: "Choose",

  consent: "Did these people agree?",
  consentNone: "Your file does not say who agreed.",
  /** When some columns were not understood, the file may say it after all. */
  consentUnused: (names: readonly string[]) => {
    const more = names.length - MOST_NAMED;
    const listed = names.slice(0, MOST_NAMED).join(", ") + (more > 0 ? ` and ${more} more` : "");
    return `We did not find a column about consent. Not used: ${listed}.`;
  },
  consentMaybe: (name: string) =>
    `What does “${name}” hold? If it says who agreed, choose that for the column. We never assume it.`,
  consentEffect: "Without consent they are saved, but Anueron cannot call or message them.",
  chooseColumn: "Choose a column",
  proof: "When and how did they agree?",
  proofHint:
    "Your file says who agreed. A yes counts only with a date and a way. This is used for the people with a yes.",
  consentCalls: "Every person in this file agreed to AI calls that are recorded.",
  consentWhatsapp: "Every person in this file agreed to WhatsApp messages.",
  consentDate: "When they agreed",
  consentMethod: "How they agreed",
  consentMethodHint: "For example: signed form at the shop",
  consentIncomplete: "Say when and how they agreed before you import.",

  /** Under the name of a field: the file's own name for it. */
  from: (column: string) => `from “${column}”`,
  fromGuess: (column: string) => `please check: “${column}”`,
  counts: (ready: number, problems: number, leftOut: number) =>
    [
      `${rows(ready)} ready to save.`,
      problems > 0 && `${rows(problems)} ${problems === 1 ? "needs" : "need"} a correction.`,
      leftOut > 0 && `${rows(leftOut)} left out by you.`,
    ]
      .filter(Boolean)
      .join(" "),

  rows: "Rows",
  include: "Import",
  includeAll: "Import all rows, on every page",
  includeRow: (row: number) => `Import row ${row}`,
  row: "Row",
  problem: "What to fix",
  edit: "Edit",
  editRow: (row: number) => `Edit row ${row}`,
  save: "Save changes",
  editHint: "This changes only what is imported, not your file.",
  notGiven: "Not given",
  keepPhone: (phone: string) => `${phone}. Leave this empty to keep it.`,

  checking: "Checking rows",
  checkAgain: "Check again",
  ready: "Ready",
  needsFix: "Need a fix",
  leftOut: "Left out",
  nothingReady: "No row can be imported yet. Fix the problems above, or choose another file.",
  import: (count: number) => `Import ${rows(count)}`,
  nothingSaved: "Nothing is saved yet.",
  fixNote: "Rows that need a fix are not imported.",
  unreadRows: "Rows that could not be read",
  done: (count: number) => `${rows(count)} imported.`,
  skipped: (count: number) => `${rows(count)} left out.`,
  startAgain: "Import another file",
};
