import type { Schemas } from "../api/client.ts";

const kinds: Record<Schemas["ContactKind"], string> = {
  new: "New caller",
  shop: "Shop",
  dealer: "Dealer",
  customer: "Customer",
  owner: "Owner",
};

const consents: Record<Schemas["ConsentPurpose"], string> = {
  ai_call: "AI calls",
  whatsapp: "WhatsApp",
  public_demo: "Public demo",
};

export const contacts = {
  title: "Contacts",
  contact: "Contact",
  onePerson: "One person",
  theirOrders: "Their orders",
  theirCalls: "Their calls",
  intro: "Anueron calls only people who agreed.",
  numbersHidden: "Phone numbers are never shown in full.",
  event: "On these days",
  events: { first_call: "Called for the first time", stopped: "Asked not to be contacted" },
  noMatch: "No contacts match",
  show: "Show",
  tabs: [
    { value: "", label: "Everyone" },
    { value: "shop", label: "Shops" },
    { value: "customer", label: "Customers" },
    { value: "stopped", label: "Do not contact" },
  ],
  stoppedChoices: { yes: "Only these", no: "Without these" },
  search: "Name or last 4 digits",
  name: "Contact",
  kind: "Type",
  language: "Language",
  noLanguage: "Not recorded",
  number: "Number",
  endsIn: (last4: string) => `Ends in ${last4}`,
  consent: "Agreed to",
  people: (count: number) => `${count} people`,
  alreadyStopped: "Already stopped",
  empty: {
    title: "No contacts yet",
    text: "An owner can import them from an Excel, CSV or PDF file.",
  },
  emptyForOwner: "Bring your list as an Excel, CSV or PDF file. You check every row first.",
  unnamed: "No name",
  phone: (last4: string) => `Number ending ${last4}`,
  kinds,
  consents,
  noConsent: "No consent",
  yes: "Yes",
  no: "No",
  stopped: "Stopped",
  suppressed: "Do not contact",
  suppress: "Stop contacting",
  suppressTitle: (who: string) => `Stop contacting ${who}?`,
  suppressedNow: (contact: string) => `Contact stopped: ${contact}.`,
  suppressText:
    "Anueron will not call or message this number again, in any playbook. This cannot be undone here.",
  import: "Import contacts",
  viewAll: "View contacts",
  importIntro: "You check every row before anything is saved.",
  consentTitle: "Consent must be real",
  consentRules: [
    "Record consent only if this person gave it themselves. Never assume it.",
    "AI calls means they agreed to be called by an AI, to the call being recorded, and to its use in this project.",
    "WhatsApp means they agreed to WhatsApp messages. It is a separate choice.",
    "Say when and how they agreed. A row with consent but without both is refused.",
    "Do not import numbers that were bought, scraped or taken from a public directory.",
  ],
  importRules: "An import only adds contacts. A row is left out if its number is already saved.",
  importHint:
    "It needs a column of phone numbers. Names, types, languages and consent are read too. Up to 500 rows and 2 MB.",
};
