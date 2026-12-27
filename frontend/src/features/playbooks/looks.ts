import type { IconName } from "../../components/Icon.tsx";
import type { Question, Spec } from "./draft.ts";

export const DIRECTION_ICONS: Record<Spec["direction"], IconName> = {
  inbound: "calls",
  outbound: "run",
  both: "history",
};

export const ANSWER_ICONS: Record<Question["type"], IconName> = {
  text: "text",
  number: "number",
  choice: "approvals",
  date: "calendar",
  line_items: "products",
  address: "place",
};
