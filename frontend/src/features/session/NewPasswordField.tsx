import { useId } from "react";
import { Icon } from "../../components/Icon.tsx";
import { strings } from "../../strings/index.ts";
import { PasswordField } from "./PasswordField.tsx";
import { brokenRules, type PasswordRule } from "./passwordRules.ts";

const RULES: readonly PasswordRule[] = ["length", "variety", "product", "email"];

interface NewPasswordFieldProps {
  label: string;
  /** Known only when the person has typed it on the same page. */
  email?: string;
  value: string;
  onChange: (value: string) => void;
}

/** A new password with its rules, each marked as soon as the text keeps it. */
export function NewPasswordField({ email, value, ...field }: NewPasswordFieldProps) {
  const id = useId();
  const broken = brokenRules(value, email);
  const next = RULES.find((rule) => broken.has(rule));
  return (
    <div className="new-password">
      <PasswordField
        {...field}
        value={value}
        autoComplete="new-password"
        maxLength={128}
        describedBy={id}
        problem={next && strings.session.passwordRules[next]}
      />
      <ul id={id} className="password-rules">
        {RULES.map((rule) => (
          <li key={rule} className={broken.has(rule) ? undefined : "is-kept"}>
            <Icon name="check" />
            {strings.session.passwordRules[rule]}
            {!broken.has(rule) && (
              <span className="visually-hidden"> {strings.session.ruleKept}</span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
