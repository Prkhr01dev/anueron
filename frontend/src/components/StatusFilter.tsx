import { strings } from "../strings/index.ts";
import { SelectField } from "./Field.tsx";

interface StatusFilterProps {
  label: string;
  /** Every status with its name. */
  names: Record<string, string>;
  /** "" for all. */
  value: string;
  onChange: (value: string) => void;
}

export function StatusFilter({ label, names, value, onChange }: StatusFilterProps) {
  const options = Object.entries(names).map(([value, label]) => ({ value, label }));
  return (
    <div className="filter">
      <SelectField
        label={label}
        options={[{ value: "", label: strings.common.all }, ...options]}
        value={value}
        onChange={onChange}
      />
    </div>
  );
}
