import { approvals } from "./approvals.ts";
import { calls } from "./calls.ts";
import { common, csv, day, errors, json, references, shell } from "./common.ts";
import { session } from "./session.ts";
import { evidence } from "./evidence.ts";
import { today } from "./today.ts";
import { contacts } from "./contacts.ts";
import { notifications } from "./notifications.ts";
import { orders } from "./orders.ts";
import { playbooks } from "./playbooks.ts";
import { products } from "./products.ts";
import { table } from "./table.ts";
import { team } from "./team.ts";

/** Everything the app says. Each section has one file in this folder, and one line here. */
export const strings = {
  common,
  day,
  errors,
  shell,
  csv,
  json,
  references,
  session,
  approvals,
  calls,
  contacts,
  evidence,
  notifications,
  orders,
  playbooks,
  products,
  table,
  team,
  today,
};
