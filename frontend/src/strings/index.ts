import { alerts } from "./alerts.ts";
import { approvals } from "./approvals.ts";
import { calls } from "./calls.ts";
import { calendar, charts, common, day, errors, json, references, shell } from "./common.ts";
import { session } from "./session.ts";
import { files } from "./files.ts";
import { evidence } from "./evidence.ts";
import { dashboard } from "./dashboard.ts";
import { home } from "./home.ts";
import { contacts } from "./contacts.ts";
import { notifications } from "./notifications.ts";
import { orders } from "./orders.ts";
import { playbooks } from "./playbooks.ts";
import { products } from "./products.ts";
import { runs } from "./runs.ts";
import { table } from "./table.ts";
import { team } from "./team.ts";

/** Everything the app says. Each section has one file in this folder, and one line here. */
export const strings = {
  common,
  calendar,
  charts,
  day,
  errors,
  shell,
  json,
  references,
  session,
  alerts,
  approvals,
  calls,
  contacts,
  dashboard,
  evidence,
  files,
  home,
  notifications,
  orders,
  playbooks,
  products,
  runs,
  table,
  team,
};
