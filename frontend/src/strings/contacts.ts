import type { Schemas } from "../api/client.ts";

const kinds: Record<Schemas["ContactKind"], string> = {
  new: "New caller",
  shop: "Shop",
  dealer: "Dealer",
  customer: "Customer",
  owner: "Owner",
};

const consents: Record<Schemas["ConsentPurpose"], string> = {
  ai_call: "Agreed to AI calls",
  whatsapp: "Agreed to WhatsApp",
  public_demo: "Agreed to the public demo",
};

export const contacts = {
  title: "Contacts",
  intro: "Only the last 4 digits of a number are ever shown.",
  empty: "No contacts yet. An owner can import them from a CSV file.",
  unnamed: "No name",
  phone: (last4: string) => `Number ending ${last4}`,
  kinds,
  consents,
  noConsent: "No consent recorded",
  suppressed: "Contact stopped",
  suppress: "Stop contacting",
  suppressLabel: (who: string) => `Stop contacting ${who}`,
  suppressTitle: (who: string) => `Stop contacting ${who}?`,
  suppressedNow: (contact: string) => `Contact stopped: ${contact}.`,
  suppressText:
    "Anueron will not call or message this number again, in any playbook. This cannot be undone here.",
  import: "Import contacts",
  importIntro: "Add new contacts with the consent they gave.",
  consentTitle: "Consent must be real",
  consentRules: [
    "Record consent only if this person gave it themselves. Never assume it.",
    "consent_calling means they agreed to be called by an AI, to the call being recorded, and to its use in this project.",
    "consent_whatsapp means they agreed to WhatsApp messages. It is a separate choice.",
    "Say when and how they agreed in consent_date and consent_method. A row with consent but without both is refused.",
    "Do not import numbers that were bought, scraped or taken from a public directory.",
  ],
  importRules: "An import only adds contacts. A row is left out if its number is already saved.",
  importHint:
    "Columns: phone and kind (shop, dealer, customer, owner or new), and optionally name, language (hi-IN or en-IN), consent_calling and consent_whatsapp (yes or no), consent_date (like 2026-12-25) and consent_method. Up to 500 rows. The first row names the columns.",
};
