export type PasswordRule = "length" | "variety" | "product" | "email";

/** The rule about the email, while nobody has typed it here. Only the server can then judge it. */
export function isUnknown(rule: PasswordRule, email = ""): boolean {
  return rule === "email" && email.trim() === "";
}

/** The server's rules in `identity/schemas.py`, repeated so that a person sees them while typing. */
export function brokenRules(password: string, email = ""): Set<PasswordRule> {
  const value = password.toLowerCase();
  const name = email.trim().toLowerCase().split("@")[0] ?? "";
  const checks: Record<PasswordRule, boolean> = {
    length: Array.from(password).length >= 12,
    variety: new Set(value).size >= 5,
    product: value !== "" && !value.includes("anueron"),
    // A one or two letter name would rule out almost every password.
    email: value !== "" && !(name.length > 2 && value.includes(name)),
  };
  const rules = Object.keys(checks) as PasswordRule[];
  return new Set(rules.filter((rule) => !checks[rule] && !isUnknown(rule, email)));
}
