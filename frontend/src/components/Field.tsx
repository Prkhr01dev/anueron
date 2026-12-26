import { useId, type ComponentProps, type ReactNode } from "react";
import { Icon } from "./Icon.tsx";

interface ControlAttributes {
  id: string;
  "aria-describedby": string | undefined;
  "aria-invalid": true | undefined;
}

interface FieldProps {
  label: string;
  hint?: string | undefined;
  /** Why the server refused what is in it. */
  problem?: string | undefined;
  /** Spread the given attributes into the control. */
  children: (control: ControlAttributes) => ReactNode;
}

/** A label, a hint and any control. */
export function Field({ label, hint, problem, children }: FieldProps) {
  const id = useId();
  const hintId = `${id}-hint`;
  const problemId = `${id}-problem`;
  const described = [problem && problemId, hint && hintId].filter(Boolean).join(" ");
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children({
        id,
        "aria-describedby": described || undefined,
        "aria-invalid": problem ? true : undefined,
      })}
      {problem && (
        <p id={problemId} className="field-problem">
          <Icon name="warning" look="small" />
          {problem}
        </p>
      )}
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

export function TextField({ label, hint, problem, onChange, ...input }: ControlProps<"input">) {
  return (
    <Field label={label} hint={hint} problem={problem}>
      {(control) => (
        <input {...control} {...input} onChange={(event) => onChange(event.target.value)} />
      )}
    </Field>
  );
}

export function TextArea({
  label,
  hint,
  problem,
  onChange,
  ...textarea
}: ControlProps<"textarea">) {
  return (
    <Field label={label} hint={hint} problem={problem}>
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
  problem,
  options,
  onChange,
  ...select
}: ControlProps<"select"> & { options: readonly Option[] }) {
  return (
    <Field label={label} hint={hint} problem={problem}>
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
