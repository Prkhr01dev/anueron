import { notifications } from "./notifications.ts";

const quantity = (quantity: number, unit: string) => `${quantity} ${unit}`;

export const orders = {
  title: "Orders",
  intro: "Only approved orders appear here.",
  empty: "No orders yet. An order appears here when its proposal is approved.",
  noMatch: "No orders match. Try removing a filter or searching for something else.",
  show: "Show",
  tabs: [
    { value: "", label: "All orders" },
    { value: "failed", label: notifications.statuses.failed },
    { value: "unknown", label: notifications.statuses.unknown },
  ],
  search: "Contact or product",
  day: "Day",
  order: "Order",
  unknownContact: "Unknown contact",
  contact: "Contact",
  lines: "Items",
  quantity,
  item: (name: string, count: number, unit: string) => `${name}, ${quantity(count, unit)}`,
  approvedAt: "Approved",
  approvedBy: "Approved by",
  messages: "WhatsApp",
  proof: "What was said",
  view: "View order",
  approval: "Open the approval",
  call: "Open the call",
};
