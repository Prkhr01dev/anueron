import { Icon } from "../components/Icon.tsx";
import { Page } from "../components/Page.tsx";
import { Account } from "../features/session/Account.tsx";
import { strings } from "../strings/index.ts";
import { moreFor } from "./navigation.ts";
import { Link } from "./router.tsx";
import { useUser } from "./user.ts";

/** What the phone's bottom bar has no room for. */
export function MorePage() {
  const others = moreFor(useUser().role);
  return (
    <Page title={strings.shell.more}>
      {others.length > 0 && (
        <ul className="list">
          {others.map((item) => (
            <li key={item.href}>
              <Link className="nav-link" href={item.href}>
                <Icon name={item.icon} />
                {item.label}
              </Link>
            </li>
          ))}
        </ul>
      )}
      <Account />
    </Page>
  );
}
