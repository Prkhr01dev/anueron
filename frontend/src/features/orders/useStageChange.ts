import { useQueryClient } from "@tanstack/react-query";
import { api, type Schemas } from "../../api/client.ts";
import { isApiError } from "../../api/errors.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { toast } from "../../components/toast.ts";
import { strings } from "../../strings/index.ts";
import { ORDERS_KEY, orderQuery } from "./queries.ts";

type Order = Schemas["OrderDetail"];

/** Says how far an order is. Handing over asks how first, in `DispatchDialog`. It sends how many steps were on the screen. */
export function useStageChange(focusId: string) {
  const client = useQueryClient();
  const change = useSubmit({
    send: ({ order, stage }: { order: Order; stage: Exclude<Order["stage"], "handed_over"> }) =>
      api("post", "/api/v1/orders/{order_id}/steps", {
        path: { order_id: order.id },
        body: { stage, seen_steps: order.steps.length },
      }),
    onSuccess: (saved) => {
      client.setQueryData(orderQuery(saved.id).queryKey, saved);
      void client.invalidateQueries();
      const { stages, moved } = strings.orders;
      toast(moved(saved.contact_name, stages[saved.stage]), focusId);
    },
    // It may have been saved after all, or somebody else was faster: show how it is now.
    onError: () => client.invalidateQueries({ queryKey: ORDERS_KEY }),
  });
  return { ...change, isStale: isApiError(change.error, "stale_version") };
}
