import type { ReactNode } from "react";
import type { Role } from "../api/client.ts";
import { ApprovalPage } from "../features/approvals/ApprovalPage.tsx";
import { ApprovalsPage } from "../features/approvals/ApprovalsPage.tsx";
import { CallPage } from "../features/calls/CallPage.tsx";
import { CallsPage } from "../features/calls/CallsPage.tsx";
import { TestCallPage } from "../features/calls/TestCallPage.tsx";
import { ContactsPage } from "../features/contacts/ContactsPage.tsx";
import { ImportContactsPage } from "../features/contacts/ImportContactsPage.tsx";
import { OrderPage } from "../features/orders/OrderPage.tsx";
import { OrdersPage } from "../features/orders/OrdersPage.tsx";
import { EditPlaybookPage } from "../features/playbooks/EditPlaybookPage.tsx";
import { PlaybookPage } from "../features/playbooks/PlaybookPage.tsx";
import { PlaybooksPage } from "../features/playbooks/PlaybooksPage.tsx";
import { ImportProductsPage } from "../features/products/ImportProductsPage.tsx";
import { ProductsPage } from "../features/products/ProductsPage.tsx";
import { AccountPage } from "../features/team/AccountPage.tsx";
import { TeamPage } from "../features/team/TeamPage.tsx";
import { TodayPage } from "../features/today/TodayPage.tsx";
import { match, type Params } from "./match.ts";
import { MorePage } from "./MorePage.tsx";
import { EVERYONE, OWNER, STAFF } from "./roles.ts";

interface Screen {
  roles: readonly Role[];
  /** Shows who answered in the words the server sends, so the app does not add its own. */
  labelsResults?: boolean;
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
  { ...screen("/today", STAFF, () => <TodayPage />), labelsResults: true },
  screen("/approvals", STAFF, () => <ApprovalsPage />),
  screen("/approvals/:id", STAFF, ({ id }) => <ApprovalPage key={id} id={id} />),
  screen("/calls", STAFF, () => <CallsPage />),
  screen("/calls/new", STAFF, () => <TestCallPage />),
  screen("/calls/:id", STAFF, ({ id }) => <CallPage key={id} id={id} />),
  screen("/orders", STAFF, () => <OrdersPage />),
  screen("/orders/:id", STAFF, ({ id }) => <OrderPage key={id} id={id} />),
  screen("/products", STAFF, () => <ProductsPage />),
  screen("/products/import", OWNER, () => <ImportProductsPage />),
  screen("/contacts", STAFF, () => <ContactsPage />),
  screen("/contacts/import", OWNER, () => <ImportContactsPage />),
  screen("/playbooks", STAFF, () => <PlaybooksPage />),
  screen("/playbooks/:id", STAFF, ({ id }) => <PlaybookPage key={id} id={id} />),
  screen("/playbooks/:id/edit", OWNER, ({ id }) => <EditPlaybookPage key={id} id={id} />),
  screen("/team", OWNER, () => <TeamPage />),
  screen("/account", STAFF, () => <AccountPage />),
  screen("/more", EVERYONE, () => <MorePage />),
];
