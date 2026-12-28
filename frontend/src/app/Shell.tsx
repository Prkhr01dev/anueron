import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Brand } from "../components/Brand.tsx";
import { Button } from "../components/Button.tsx";
import { EmptyState } from "../components/EmptyState.tsx";
import { Icon, type IconName } from "../components/Icon.tsx";
import { Page } from "../components/Page.tsx";
import { ToastArea } from "../components/ToastArea.tsx";
import { AlertBell } from "../features/alerts/AlertBell.tsx";
import { openCountQuery } from "../features/approvals/queries.ts";
import { useIsFreeOwner } from "../features/plan/queries.ts";
import { Account } from "../features/session/Account.tsx";
import { remember, remembered } from "../remembered.ts";
import { strings } from "../strings/index.ts";
import { ANNOUNCER } from "./announce.ts";
import { groupsFor, homeOf, startPageOf, tabsFor } from "./navigation.ts";
import { Link, useAddress, usePath } from "./router.tsx";
import { STAFF } from "./roles.ts";
import { ScreenBoundary } from "./ScreenBoundary.tsx";
import { ScreenBar } from "./screenBar.ts";
import { SCREENS } from "./screens.tsx";
import { useKeys } from "./useKeys.ts";
import { useUser } from "./user.ts";

export function Shell() {
  const { id, role } = useUser();
  const isFree = useIsFreeOwner();
  const path = useScreenPath();
  const address = useAddress();
  const [isNarrow, setIsNarrow] = useState(() => remembered("menu") === "narrow");
  const [bar, setBar] = useState<HTMLElement | null>(null);

  function turnMenu(): void {
    remember("menu", isNarrow ? "wide" : "narrow");
    setIsNarrow(!isNarrow);
  }
  useKeys({ "[": turnMenu });

  return (
    <div className={isNarrow ? "shell slim" : "shell"}>
      <a className="skip" href="#main">
        {strings.shell.skip}
      </a>
      <p {...ANNOUNCER} />
      <div className="sidebar">
        <div className="sidebar-top">
          <Brand />
          <Button
            look="bare"
            isIcon
            aria-label={strings.shell.menu}
            aria-expanded={!isNarrow}
            onClick={turnMenu}
          >
            <Icon name="panel" />
          </Button>
        </div>
        <nav aria-label={strings.shell.sections}>
          {groupsFor(role, isFree).map(({ name, items }) => (
            <div key={name} className="navigation-group">
              <h2>{name}</h2>
              <ul>
                {items.map((item) => (
                  <li key={item.href}>
                    <NavigationLink path={path} hasTip={isNarrow} {...item} />
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>
        <Account />
      </div>
      <main id="main" tabIndex={-1}>
        <header className="screen-bar">
          <div className="bar-screen" ref={setBar} />
          {STAFF.includes(role) && <AlertBell key={id} userId={id} />}
        </header>
        {bar && (
          <ScreenBar value={bar}>
            <ScreenBoundary address={address}>
              <CurrentScreen path={path} />
            </ScreenBoundary>
          </ScreenBar>
        )}
      </main>
      <nav className="bottom-bar" aria-label={strings.shell.sections}>
        {tabsFor(role).map((item) => (
          <NavigationLink key={item.href} path={path} {...item} />
        ))}
        <NavigationLink path={path} href="/more" label={strings.shell.more} icon="more" />
      </nav>
      <ToastArea />
    </div>
  );
}

function useScreenPath(): string {
  const path = usePath();
  const { role } = useUser();
  return path === "/" ? startPageOf(role) : path;
}

function CurrentScreen({ path }: { path: string }) {
  const { role } = useUser();
  const found = SCREENS.find(({ open }) => open(path) !== null);
  if (!found) return <Refusal {...strings.shell.notFound} />;
  return found.roles.includes(role) ? found.open(path) : <Refusal {...strings.shell.notAllowed} />;
}

function Refusal({ title, text }: { title: string; text: string }) {
  const { role } = useUser();
  const start = homeOf(role);
  return (
    <Page title={title}>
      <EmptyState icon="search" text={text}>
        <Link className="button" href={start}>
          {start === "/more" ? strings.shell.goToMenu : strings.shell.goHome}
        </Link>
      </EmptyState>
    </Page>
  );
}

interface NavigationLinkProps {
  path: string;
  href: string;
  label: string;
  icon: IconName;
  /** Shows the name under the pointer where only the icon is drawn. */
  hasTip?: boolean;
}

function NavigationLink({ path, href, label, icon, hasTip = false }: NavigationLinkProps) {
  const isCurrent = path === href || path.startsWith(`${href}/`);
  return (
    <Link
      className="nav-link"
      href={href}
      title={hasTip ? label : undefined}
      aria-current={isCurrent ? "page" : undefined}
    >
      <Icon name={icon} />
      <span className="nav-label">{label}</span>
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
