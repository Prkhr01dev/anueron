import { useQuery } from "@tanstack/react-query";
import { Brand } from "../components/Brand.tsx";
import { EmptyState } from "../components/EmptyState.tsx";
import { Icon, type IconName } from "../components/Icon.tsx";
import { Page } from "../components/Page.tsx";
import { ToastArea } from "../components/ToastArea.tsx";
import { openCountQuery } from "../features/approvals/queries.ts";
import { Account } from "../features/session/Account.tsx";
import { strings } from "../strings/index.ts";
import { ANNOUNCER } from "./announce.ts";
import { navigationFor } from "./navigation.ts";
import { Link, usePath } from "./router.tsx";
import { STAFF } from "./roles.ts";
import { SCREENS } from "./screens.tsx";
import { useUser } from "./user.ts";

export function Shell() {
  const { role } = useUser();
  const items = navigationFor(role);
  const path = useScreenPath();
  return (
    <div className="shell">
      <a className="skip" href="#main">
        {strings.shell.skip}
      </a>
      <p {...ANNOUNCER} />
      <aside className="sidebar">
        <Brand />
        <nav aria-label={strings.shell.sections}>
          {items.map((item) => (
            <NavigationLink key={item.href} path={path} {...item} />
          ))}
        </nav>
        <Account />
      </aside>
      <div className="workspace">
        <header className="phone-header">
          <Brand />
          {STAFF.includes(role) && (
            <Link className="button quiet" href="/account" title={strings.team.account}>
              {strings.session.roles[role]}
            </Link>
          )}
        </header>
        <CurrentScreen path={path} />
      </div>
      <nav className="bottom-bar" aria-label={strings.shell.sections}>
        {items
          .filter((item) => item.isPrimary)
          .map((item) => (
            <NavigationLink key={item.href} path={path} {...item} />
          ))}
        <NavigationLink path={path} href="/more" label={strings.shell.more} icon="more" />
      </nav>
      <ToastArea />
    </div>
  );
}

/** The first section this person may see is their home. */
function useScreenPath(): string {
  const path = usePath();
  const { role } = useUser();
  return path === "/" ? (navigationFor(role)[0]?.href ?? "/more") : path;
}

function CurrentScreen({ path }: { path: string }) {
  const { role } = useUser();
  const found = SCREENS.find(({ open }) => open(path) !== null);
  const isAllowed = found?.roles.includes(role) ?? false;
  return (
    <>
      <p className="simulated">{strings.shell.simulated}</p>
      <main id="main" tabIndex={-1}>
        {!found && <Refusal {...strings.shell.notFound} />}
        {found && (isAllowed ? found.open(path) : <Refusal {...strings.shell.notAllowed} />)}
      </main>
    </>
  );
}

function Refusal({ title, text }: { title: string; text: string }) {
  return (
    <Page title={title}>
      <EmptyState text={text} />
    </Page>
  );
}

interface NavigationLinkProps {
  path: string;
  href: string;
  label: string;
  icon: IconName;
}

function NavigationLink({ path, href, label, icon }: NavigationLinkProps) {
  const isCurrent = path === href || path.startsWith(`${href}/`);
  return (
    <Link className="nav-link" href={href} aria-current={isCurrent ? "page" : undefined}>
      <Icon name={icon} />
      {label}
      {href === "/approvals" && <WaitingCount />}
    </Link>
  );
}

function WaitingCount() {
  const { data } = useQuery(openCountQuery);
  if (!data?.count) return null;
  return (
    <span className="count">
      {data.count}
      <span className="visually-hidden"> {strings.shell.waiting}</span>
    </span>
  );
}
