import { keepPreviousData, useQuery } from "@tanstack/react-query";
import type { Audience } from "./audience.ts";
import { previewQuery } from "./queries.ts";
import { useSettled } from "./useSettled.ts";

/** What the server makes of the choices so far. `message` is "" for none. */
export function useCallPlan(playbookId: string | null, audience: Audience | null, message: string) {
  const settled = useSettled(message.trim());
  const plan = {
    // Neither is sent while it is not chosen.
    playbook_id: playbookId ?? "",
    audience: audience ?? { everyone: false },
    message: settled || null,
  };
  const query = useQuery({
    ...previewQuery(plan),
    enabled: playbookId !== null && audience !== null,
    placeholderData: keepPreviousData,
  });
  const isCurrent = settled === message.trim() && !query.isPlaceholderData && !query.isFetching;
  return { plan, query, isCurrent };
}

export type CallPlanState = ReturnType<typeof useCallPlan>;
