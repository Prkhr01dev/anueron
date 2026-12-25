import type { Role } from "../api/client.ts";
import type { IconName } from "../components/Icon.tsx";
import { strings } from "../strings/index.ts";
import { OWNER, STAFF } from "./roles.ts";

interface NavigationItem {
  href: string;
  label: string;
  icon: IconName;
  roles: readonly Role[];
  /** On phones the bottom bar holds up to four of these. The rest are listed under More. */
  isPrimary?: boolean;
}

const { approvals, calls, contacts, orders, playbooks, products, team, today } = strings;

const NAVIGATION: readonly NavigationItem[] = [
  { href: "/today", label: today.title, icon: "today", roles: STAFF, isPrimary: true },
  { href: "/approvals", label: approvals.title, icon: "approvals", roles: STAFF, isPrimary: true },
  { href: "/calls", label: calls.title, icon: "calls", roles: STAFF, isPrimary: true },
  { href: "/orders", label: orders.title, icon: "orders", roles: STAFF, isPrimary: true },
  { href: "/products", label: products.title, icon: "products", roles: STAFF },
  { href: "/contacts", label: contacts.title, icon: "contacts", roles: STAFF },
  { href: "/playbooks", label: playbooks.title, icon: "playbooks", roles: STAFF },
  { href: "/team", label: team.title, icon: "team", roles: OWNER },
  { href: "/account", label: team.account, icon: "account", roles: STAFF },
];

export function navigationFor(role: Role): NavigationItem[] {
  return NAVIGATION.filter((item) => item.roles.includes(role));
}
