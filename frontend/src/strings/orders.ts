export const orders = {
  title: "Orders",
  intro: "Every order here was approved by a person.",
  empty: "No orders yet. An order appears here when its proposal is approved.",
  order: "Order",
  unknownContact: "Unknown contact",
  products: (count: number) => (count === 1 ? "1 product" : `${count} products`),
  contact: "Contact",
  createdAt: "Created",
  lines: "Items",
  quantity: (quantity: number, unit: string) => `${quantity} ${unit}`,
  approval: "See the approval and what was said",
};
