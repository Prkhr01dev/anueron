import { strings } from "../../strings/index.ts";
import type { FieldName, Values } from "./plan.ts";
import { ValueField } from "./ValueField.tsx";

const { files } = strings;

interface ForAllProps {
  fields: readonly FieldName[];
  values: Values;
  onChange: (values: Values) => void;
}

/** What the import needs but the file has no column for. */
export function ForAll({ fields, values, onChange }: ForAllProps) {
  if (fields.length === 0) return null;
  return (
    <fieldset className="field-group">
      <legend>{files.sameForAll}</legend>
      <p className="muted small">{files.sameForAllHint}</p>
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
