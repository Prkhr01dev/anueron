import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";

/** Plain words for our codes. WhatsApp's own codes are shown, so someone can look them up. */
export function explainReason(code: string): string {
  const { reasons, otherReason } = strings.notifications;
  const known = knownKey(reasons, code);
  return (known !== null && reasons[known]) || otherReason(code);
}
