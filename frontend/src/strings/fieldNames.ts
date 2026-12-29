import { bills } from "./bills.ts";
import { demo } from "./demo.ts";
import { orders } from "./orders.ts";
import { playbooks } from "./playbooks.ts";

/** What the page calls the fields that the server names in a refusal. */
export const fieldNames: Readonly<Record<string, string>> = {
  price: "Price",
  q: "Search",
  message: "Your message",
  items: "Products",
  email: "Email",
  password: "Password",
  current_password: "Current password",
  new_password: "New password",
  reason: "Reason",
  name: playbooks.name,
  business_name: playbooks.businessName,
  goal: playbooks.goal,
  languages: playbooks.spokenLanguages,
  opening: playbooks.openingLine,
  hand_over_when: playbooks.handOver,
  fields: playbooks.questions,
  ask: playbooks.ask,
  key: playbooks.key,
  max_length: playbooks.maxLength,
  min: playbooks.min,
  max: playbooks.max,
  options: playbooks.options,
  within_days: playbooks.withinDays,
  max_items: playbooks.maxItems,
  max_quantity: playbooks.maxQuantity,
  vehicle: orders.leaving.vehicle,
  vehicle_number: orders.leaving.number,
  driver: orders.leaving.driver,
  supervisor: orders.leaving.supervisor,
  dispatch: orders.leaving.way,
  "dispatch.vehicle": orders.leaving.vehicle,
  "dispatch.vehicle_number": orders.leaving.number,
  "dispatch.driver": orders.leaving.driver,
  "dispatch.supervisor": orders.leaving.supervisor,
  prices: bills.form.prices,
  delivery: bills.form.delivery,
  discount: bills.form.discount,
  note: bills.form.note,
  seller_address: bills.form.address,
  seller_phone: bills.form.phone,
  seller_gstin: bills.form.gstin,
  "agreement.agreed_on": demo.sharing.agreedOn,
  "agreement.method": demo.sharing.method,
};

export const inQuestion = playbooks.question;
export const onLine = (position: number) => `Line ${position}`;
