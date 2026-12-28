import type { Schemas } from "../../api/client.ts";
import { formatShortDay, todayInIndia } from "../../format.ts";
import { dayAfter } from "../../json.ts";
import { strings } from "../../strings/index.ts";

const { due: text, groups } = strings.orders;

type Order = Pick<Schemas["OrderDetail"], "needed_by" | "needed_by_unclear" | "stage">;

interface Due {
  kind: "late" | "today" | "later" | "past" | "unclear" | "none";
  text: string;
}

/** When an order is needed, in words. Once it is handed over it is no longer late. */
export function dueOf(order: Order, today = todayInIndia()): Due {
  const { needed_by: day, stage } = order;
  if (!day) {
    return order.needed_by_unclear
      ? { kind: "unclear", text: text.unclear }
      : { kind: "none", text: text.none };
  }
  if (stage === "handed_over") return { kind: "past", text: text.was(day) };
  if (day === today) return { kind: "today", text: text.today };
  if (day < today) {
    const isYesterday = day === dayAfter(today, -1);
    return { kind: "late", text: text.late(isYesterday ? text.yesterday : formatShortDay(day)) };
  }
  return { kind: "later", text: day === dayAfter(today, 1) ? text.tomorrow : text.on(day) };
}

/** What is most urgent first. Orders without a clear day come last. */
export function byDueDay<Row extends Order>(orders: readonly Row[]): Row[] {
  const place = ({ needed_by, needed_by_unclear }: Row) =>
    needed_by ?? (needed_by_unclear ? "unclear" : "without");
  return orders.toSorted((a, b) => (place(a) < place(b) ? -1 : Number(place(a) > place(b))));
}

/** The heading that an order stands under in that order. */
export function dueGroupOf(order: Order, today = todayInIndia()): string {
  const { kind } = dueOf(order, today);
  if (kind === "late" || kind === "today" || kind === "unclear") return groups[kind];
  if (!order.needed_by) return groups.none;
  return order.needed_by === dayAfter(today, 1) ? groups.tomorrow : formatShortDay(order.needed_by);
}
