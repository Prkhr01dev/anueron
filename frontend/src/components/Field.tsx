import { useId, type ComponentProps, type ReactNode } from "react";

interface FieldProps {
  label: string;
  hint?: string | undefined;
  /** Spread the given attributes into the control. */
  children: (control: { id: string; "aria-describedby": string | undefined }) => ReactNode;
}

/** A label, a hint and any control. */
export function Field({ label, hint, children }: FieldProps) {
  const id = useId();
  const hintId = `${id}-hint`;
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children({ id, "aria-describedby": hint ? hintId : undefined })}
      {hint && (
        <p id={hintId} className="muted">
          {hint}
        </p>
      )}
    </div>
  );
}

/** A native control's own attributes, but labelled and holding a string. */
type ControlProps<Tag extends "input" | "select" | "textarea"> = Omit<
  ComponentProps<Tag>,
  "id" | "value" | "onChange" | "children"
> &
  Omit<FieldProps, "children"> & { value: string; onChange: (value: string) => void };

export function TextField({ label, hint, onChange, ...input }: ControlProps<"input">) {
  return (
    <Field label={label} hint={hint}>
      {(control) => (
        <input {...control} {...input} onChange={(event) => onChange(event.target.value)} />
      )}
    </Field>
  );
}

export function TextArea({ label, hint, onChange, ...textarea }: ControlProps<"textarea">) {
  return (
    <Field label={label} hint={hint}>
      {(control) => (
        <textarea {...control} {...textarea} onChange={(event) => onChange(event.target.value)} />
      )}
    </Field>
  );
}

export interface Option {
  value: string;
  label: string;
}

export function SelectField({
  label,
  hint,
  options,
  onChange,
  ...select
}: ControlProps<"select"> & { options: readonly Option[] }) {
  return (
    <Field label={label} hint={hint}>
      {(control) => (
        <select {...control} {...select} onChange={(event) => onChange(event.target.value)}>
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      )}
    </Field>
  );
}
