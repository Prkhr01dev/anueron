import { strings } from "../../strings/index.ts";
import { SelectField, TextField } from "../Field.tsx";
import { optionsFrom } from "../Toolbar.tsx";
import type { FieldName } from "./plan.ts";

const { contacts, files, json, playbooks } = strings;

const YES_NO = { yes: json.yes, no: json.no };
const CHOICES: Partial<Record<FieldName, Record<string, string>>> = {
  kind: contacts.kinds,
  language: playbooks.languages,
  consent_calling: YES_NO,
  consent_whatsapp: YES_NO,
};

interface ValueFieldProps {
  field: FieldName;
  value: string;
  empty: string;
  hint?: string | undefined;
  onChange: (value: string) => void;
}

/** One value of a row. Where only some words are allowed, they are choices. */
export function ValueField({ field, value, empty, hint, onChange }: ValueFieldProps) {
  const label = files.fields[field];
  const names = CHOICES[field];
  if (!names) {
    return (
      <TextField
        label={label}
        hint={hint}
        value={value}
        maxLength={200}
        inputMode={field === "phone" ? "tel" : field === "stock" ? "numeric" : undefined}
        type={field === "consent_date" ? "date" : "text"}
        onChange={onChange}
      />
    );
  }
  // What the file says stays a choice, because the server knows more words than this page.
  const own = value && !Object.hasOwn(names, value) ? [{ value, label: value }] : [];
  return (
    <SelectField
      label={label}
      value={value}
      options={[{ value: "", label: empty }, ...own, ...optionsFrom(names)]}
      onChange={onChange}
    />
  );
}
