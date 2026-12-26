import { useEffect, useRef, useState } from "react";
import { Field } from "../../components/Field.tsx";
import { strings } from "../../strings/index.ts";

const { session } = strings;

interface PasswordFieldProps {
  label: string;
  hint?: string;
  autoComplete: "current-password" | "new-password";
  maxLength?: number;
  /** The ID of what explains it, when that is not a hint. */
  describedBy?: string;
  /** Why it cannot be sent yet. The browser shows it at the field. */
  problem?: string | undefined;
  value: string;
  onChange: (value: string) => void;
}

/** A password that the person can look at before sending it. */
export function PasswordField({
  label,
  hint,
  onChange,
  describedBy,
  problem = "",
  ...input
}: PasswordFieldProps) {
  const [isShown, setIsShown] = useState(false);
  const field = useRef<HTMLInputElement>(null);
  useEffect(() => field.current?.setCustomValidity(problem), [problem]);
  return (
    <Field label={label} hint={hint}>
      {(control) => (
        <div className="password">
          <input
            {...control}
            {...input}
            ref={field}
            aria-describedby={describedBy ?? control["aria-describedby"]}
            type={isShown ? "text" : "password"}
            autoCapitalize="none"
            spellCheck={false}
            required
            onChange={({ target }) => onChange(target.value)}
          />
          <button
            type="button"
            aria-label={isShown ? session.hidePassword : session.showPassword}
            onClick={() => setIsShown(!isShown)}
          >
            {isShown ? session.hide : session.show}
          </button>
        </div>
      )}
    </Field>
  );
}
