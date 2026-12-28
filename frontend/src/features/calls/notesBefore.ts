import type { IconName } from "../../components/Icon.tsx";
import { strings } from "../../strings/index.ts";
import type { PlanState } from "../plan/state.ts";

const { test } = strings.calls;

/** What to know before a call starts. Nothing where none can. Only a full account pays for calls. */
export function notesBefore(plan: PlanState): { icon: IconName; text: string }[] {
  if (plan === "used") return [];
  return [
    { icon: "info", text: plan === "full" ? test.cost : test.recorded },
    { icon: "hang_up", text: test.leaving },
  ];
}
