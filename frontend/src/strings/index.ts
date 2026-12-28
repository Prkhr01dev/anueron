import { alerts } from "./alerts.ts";
import { approvals } from "./approvals.ts";
import { bills } from "./bills.ts";
import { calls } from "./calls.ts";
import { actionName, calendar, charts, common, errors, json, references, shell } from "./common.ts";
import { session } from "./session.ts";
import { files } from "./files.ts";
import { demo } from "./demo.ts";
import { evidence } from "./evidence.ts";
import { dashboard } from "./dashboard.ts";
import { home } from "./home.ts";
import { contacts } from "./contacts.ts";
import { notifications } from "./notifications.ts";
import { orders } from "./orders.ts";
import { plan } from "./plan.ts";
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
  errors,
  shell,
  json,
  references,
  actionName,
  session,
  alerts,
  approvals,
  bills,
  calls,
  contacts,
  dashboard,
  demo,
  evidence,
  files,
  home,
  notifications,
  orders,
  plan,
  playbooks,
  products,
  runs,
  table,
  team,
};
