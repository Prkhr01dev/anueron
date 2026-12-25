import { useState } from "react";
import { Field } from "../../components/Field.tsx";
import { strings } from "../../strings/index.ts";

const { session } = strings;

interface PasswordFieldProps {
  label: string;
  hint?: string;
  autoComplete: "current-password" | "new-password";
  minLength?: number;
  maxLength?: number;
  value: string;
  onChange: (value: string) => void;
}

/** A password that the person can look at before sending it. */
export function PasswordField({ label, hint, onChange, ...input }: PasswordFieldProps) {
  const [isShown, setIsShown] = useState(false);
  return (
    <Field label={label} hint={hint}>
      {(control) => (
        <div className="password">
          <input
            {...control}
            {...input}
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
