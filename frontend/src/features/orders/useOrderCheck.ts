import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { isOutcomeUnknown } from "../../api/errors.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { orderQuery } from "./queries.ts";

export interface OrderCheck {
  /** Nothing may be sent until the order was looked at. */
  isUnknown: boolean;
  isChecking: boolean;
  /** What the last look at the order said about this error. */
  result: "not_saved" | "failed" | null;
  ask: () => void;
}

/**
 * After a change without an answer, looks whether it was saved. It sends nothing itself.
 * `settle` gets the order as it is now, and says whether that settles it.
 */
export function useOrderCheck(
  orderId: string,
  error: Error | null,
  settle: (order: Schemas["OrderDetail"]) => boolean,
): OrderCheck {
  const client = useQueryClient();
  const [checked, setChecked] = useState<{
    error: Error | null;
    result: OrderCheck["result"];
  } | null>(null);
  const query = orderQuery(orderId);
  const look = useSubmit({
    send: async () => {
      // One that began before the change would not show it.
      await client.cancelQueries({ queryKey: query.queryKey });
      return client.query({ ...query, staleTime: 0 });
    },
    onSuccess: (order) => {
      if (!settle(order)) setChecked({ error, result: "not_saved" });
    },
    onError: () => setChecked({ error, result: "failed" }),
  });
  // A new attempt has another error, so an old result never speaks for it.
  const result = error && checked?.error === error ? checked.result : null;
  return {
    isUnknown: isOutcomeUnknown(error) && result !== "not_saved",
    isChecking: look.isBusy,
    result,
    ask: () => look.submit(),
  };
}
