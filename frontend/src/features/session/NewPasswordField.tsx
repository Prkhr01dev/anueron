import { useId } from "react";
import { Icon } from "../../components/Icon.tsx";
import { strings } from "../../strings/index.ts";
import { PasswordField } from "./PasswordField.tsx";
import { brokenRules, isUnknown, type PasswordRule } from "./passwordRules.ts";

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
        {RULES.map((rule) => {
          const isKept = !broken.has(rule) && !isUnknown(rule, email);
          return (
            <li key={rule} className={isKept ? "is-kept" : undefined}>
              <Icon name="check" />
              {strings.session.passwordRules[rule]}
              {isKept && <span className="visually-hidden"> {strings.session.ruleKept}</span>}
              {isUnknown(rule, email) && ` ${strings.session.ruleUnknown}`}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
