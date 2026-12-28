import type { Role } from "../api/client.ts";
import type { IconName } from "../components/Icon.tsx";
import { strings } from "../strings/index.ts";
import { OWNER, STAFF } from "./roles.ts";

interface NavigationItem {
  href: string;
  label: string;
  icon: IconName;
  roles: readonly Role[];
  /** Only for an account on the free plan. */
  isForFree?: boolean;
}

interface NavigationGroup {
  name: string;
  items: readonly NavigationItem[];
}

const { approvals, calls, contacts, dashboard, home, shell } = strings;
const { orders, plan, playbooks, products, runs, team } = strings;

const NAVIGATION: readonly NavigationGroup[] = [
  {
    name: shell.groups.work,
    items: [
      { href: "/home", label: home.title, icon: "home", roles: STAFF },
      { href: "/dashboard", label: dashboard.title, icon: "chart", roles: STAFF },
      { href: "/approvals", label: approvals.title, icon: "approvals", roles: STAFF },
      { href: "/calls", label: calls.title, icon: "calls", roles: STAFF },
      { href: "/runs", label: runs.callPeople, icon: "run", roles: STAFF },
    ],
  },
  {
    name: shell.groups.records,
    items: [
      { href: "/orders", label: orders.title, icon: "orders", roles: STAFF },
      { href: "/products", label: products.title, icon: "products", roles: STAFF },
      { href: "/contacts", label: contacts.title, icon: "contacts", roles: STAFF },
    ],
  },
  {
    name: shell.groups.setUp,
    items: [
      { href: "/playbooks", label: playbooks.title, icon: "playbooks", roles: STAFF },
      { href: "/team", label: team.title, icon: "team", roles: OWNER },
      { href: "/plan", label: plan.title, icon: "clock", roles: OWNER, isForFree: true },
      { href: "/account", label: team.profile.title, icon: "account", roles: STAFF },
    ],
  },
];

/** On phones, the bar at the bottom. */
const TABS: readonly string[] = ["/home", "/approvals", "/calls", "/dashboard"];

export function groupsFor(role: Role, isFree = false): NavigationGroup[] {
  return NAVIGATION.map(({ name, items }) => ({
    name,
    items: items.filter(({ roles, isForFree }) => roles.includes(role) && (isFree || !isForFree)),
  })).filter(({ items }) => items.length > 0);
}

function navigationFor(role: Role): NavigationItem[] {
  return groupsFor(role).flatMap(({ items }) => items);
}

export function tabsFor(role: Role): NavigationItem[] {
  const items = navigationFor(role);
  return TABS.flatMap((href) => items.find((item) => item.href === href) ?? []);
}

/** The rest, under More. The profile is the card on top of that page. */
export function moreFor(role: Role, isFree: boolean): NavigationGroup[] {
  const elsewhere = [...TABS, "/account"];
  return groupsFor(role, isFree)
    .map(({ name, items }) => ({
      name,
      items: items.filter(({ href }) => !elsewhere.includes(href)),
    }))
    .filter(({ items }) => items.length > 0);
}

/** Owners set the work up, so they start with the assistant. Managers start with how it goes. */
const START: Record<Role, string> = { owner: "/home", manager: "/dashboard", demo: "/more" };

/** Where a dead end leads. The public demo has no home. */
export function homeOf(role: Role): string {
  return groupsFor(role).some(({ items }) => items.some(({ href }) => href === "/home"))
    ? "/home"
    : START[role];
}

export function startPageOf(role: Role): string {
  return START[role];
}
