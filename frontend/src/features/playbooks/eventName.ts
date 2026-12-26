import { humanise } from "../../format.ts";

/** "Order approved" from order.approved */
export function eventName(event: string): string {
  return humanise(event.replace(".", " "));
}
