import type { ReactNode } from "react";
import type { Role } from "../api/client.ts";
import { AccuracyPage } from "../features/accuracy/AccuracyPage.tsx";
import { ApprovalsPage } from "../features/approvals/ApprovalsPage.tsx";
import { CallPage } from "../features/calls/CallPage.tsx";
import { CallsPage } from "../features/calls/CallsPage.tsx";
import { TestCallPage } from "../features/calls/TestCallPage.tsx";
import { ContactsPage } from "../features/contacts/ContactsPage.tsx";
import { ImportContactsPage } from "../features/contacts/ImportContactsPage.tsx";
import { DashboardPage } from "../features/dashboard/DashboardPage.tsx";
import { TodayRedirect } from "../features/dashboard/TodayRedirect.tsx";
import { HomePage } from "../features/home/HomePage.tsx";
import { BillPage } from "../features/orders/BillPage.tsx";
import { OrderPage } from "../features/orders/OrderPage.tsx";
import { OrdersPage } from "../features/orders/OrdersPage.tsx";
import { PlanPage } from "../features/plan/PlanPage.tsx";
import { EditPlaybookPage } from "../features/playbooks/EditPlaybookPage.tsx";
import { PlaybookPage } from "../features/playbooks/PlaybookPage.tsx";
import { PlaybooksPage } from "../features/playbooks/PlaybooksPage.tsx";
import { ImportProductsPage } from "../features/products/ImportProductsPage.tsx";
import { ProductsPage } from "../features/products/ProductsPage.tsx";
import { NewRunPage } from "../features/runs/NewRunPage.tsx";
import { RunPage } from "../features/runs/RunPage.tsx";
import { RunsPage } from "../features/runs/RunsPage.tsx";
import { AccountPage } from "../features/team/AccountPage.tsx";
import { TeamPage } from "../features/team/TeamPage.tsx";
import { match, type Params } from "./match.ts";
import { MorePage } from "./MorePage.tsx";
import { EVERYONE, OWNER, STAFF } from "./roles.ts";

interface Screen {
  roles: readonly Role[];
  /** The screen for this path, or null when the path is another one's. */
  open: (path: string) => ReactNode;
}

function screen<Pattern extends string>(
  pattern: Pattern,
  roles: readonly Role[],
  render: (params: Params<Pattern>) => ReactNode,
): Screen {
  return {
    roles,
    open: (path) => {
      const params = match(pattern, path);
      return params === null ? null : render(params);
    },
  };
}

/** The first match wins, so `/calls/new` comes before `/calls/:id`. */
export const SCREENS: readonly Screen[] = [
  screen("/home", STAFF, () => <HomePage />),
  screen("/dashboard", STAFF, () => <DashboardPage />),
  screen("/accuracy", STAFF, () => <AccuracyPage />),
  screen("/today", STAFF, () => <TodayRedirect />),
  screen("/approvals", STAFF, () => <ApprovalsPage />),
  screen("/approvals/:id", STAFF, ({ id }) => <ApprovalsPage id={id} />),
  screen("/calls", STAFF, () => <CallsPage />),
  screen("/calls/new", STAFF, () => <TestCallPage />),
  screen("/calls/:id", STAFF, ({ id }) => <CallPage key={id} id={id} />),
  screen("/runs", STAFF, () => <RunsPage />),
  screen("/runs/new", OWNER, () => <NewRunPage />),
  screen("/runs/:id", STAFF, ({ id }) => <RunPage key={id} id={id} />),
  screen("/orders", STAFF, () => <OrdersPage />),
  screen("/orders/:id", STAFF, ({ id }) => <OrderPage key={id} id={id} />),
  screen("/bills/:id", STAFF, ({ id }) => <BillPage key={id} id={id} />),
  screen("/products", STAFF, () => <ProductsPage />),
  screen("/products/import", OWNER, () => <ImportProductsPage />),
  screen("/contacts", STAFF, () => <ContactsPage />),
  screen("/contacts/import", OWNER, () => <ImportContactsPage />),
  screen("/playbooks", STAFF, () => <PlaybooksPage />),
  screen("/playbooks/:id", STAFF, ({ id }) => <PlaybookPage key={id} id={id} />),
  screen("/playbooks/:id/edit", OWNER, ({ id }) => <EditPlaybookPage key={id} id={id} />),
  screen("/team", OWNER, () => <TeamPage />),
  screen("/plan", STAFF, () => <PlanPage />),
  screen("/account", STAFF, () => <AccountPage />),
  screen("/more", EVERYONE, () => <MorePage />),
];
