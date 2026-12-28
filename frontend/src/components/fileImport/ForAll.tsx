import { strings } from "../../strings/index.ts";
import type { FieldName, Values } from "./plan.ts";
import { ValueField } from "./ValueField.tsx";

const { files } = strings;

interface ForAllProps {
  title: string;
  hint: string;
  fields: readonly FieldName[];
  values: Values;
  onChange: (values: Values) => void;
}

/** What the import needs but the file has no column for. */
export function ForAll({ title, hint, fields, values, onChange }: ForAllProps) {
  if (fields.length === 0) return null;
  return (
    <fieldset className="field-group">
      <legend>{title}</legend>
      <p className="muted small">{hint}</p>
      <div className="field-row">
        {fields.map((field) => (
          <ValueField
            key={field}
            field={field}
            value={values[field] ?? ""}
            empty={files.chooseOne}
            onChange={(value) => onChange({ ...values, [field]: value })}
          />
        ))}
      </div>
    </fieldset>
  );
}
