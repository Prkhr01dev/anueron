import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { EmptyState } from "../../components/EmptyState.tsx";
import { Page } from "../../components/Page.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { RowMenu } from "../../components/RowMenu.tsx";
import { Tag } from "../../components/Tag.tsx";
import { humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import type { Spec } from "./draft.ts";
import { playbooksQuery } from "./queries.ts";

const { playbooks } = strings;

export function PlaybooksPage() {
  const query = useQuery(playbooksQuery);
  return (
    <Page title={playbooks.title} intro={playbooks.intro}>
      <QueryView query={query}>
        {(items) =>
          items.length === 0 ? (
            <EmptyState text={playbooks.empty} />
          ) : (
            <>
              <ul className="card settings" aria-label={playbooks.title}>
                {items.map((playbook) => (
                  <PlaybookRow key={playbook.id} playbook={playbook} />
                ))}
              </ul>
              <p className="muted small">{playbooks.versionsNote}</p>
            </>
          )
        }
      </QueryView>
    </Page>
  );
}

function PlaybookRow({ playbook }: { playbook: Schemas["PlaybookSummary"] }) {
  const { id, name, published_version, has_draft, spec } = playbook;
  const isOwner = useUser().role === "owner";
  const view = href("/playbooks/:id", { id });
  return (
    <li className="setting">
      <div>
        <div className="tags">
          <h2>
            <Link className="plain-link" href={view}>
              {name}
            </Link>
          </h2>
          {published_version === null ? (
            <Tag text={playbooks.unpublished} />
          ) : (
            <Tag tone="good" text={playbooks.published(published_version)} />
          )}
          {has_draft && <Tag tone="attention" text={playbooks.hasDraft} />}
        </div>
        {spec && (
          <>
            <p className="playbook-goal">{spec.goal}</p>
            <p className="muted small">{summaryOf(spec)}</p>
          </>
        )}
      </div>
      <div className="setting-side">
        <Link className="button quiet wide-only" href={view}>
          {has_draft ? playbooks.openDraft : playbooks.open}
        </Link>
        <RowMenu
          name={name}
          items={[
            { label: playbooks.open, icon: "eye", href: view },
            ...(isOwner
              ? [
                  {
                    label: playbooks.edit,
                    icon: "edit" as const,
                    href: href("/playbooks/:id/edit", { id }),
                  },
                ]
              : []),
          ]}
        />
      </div>
    </li>
  );
}

/** "We call people. Hindi, English. May propose: create order." */
function summaryOf({ direction, languages, actions = [] }: Spec): string {
  return [
    playbooks.directions[direction],
    languages.map((language) => playbooks.languages[language]).join(", "),
    actions.length > 0
      ? playbooks.mayPropose(actions.map(({ use }) => humanise(use).toLowerCase()).join(", "))
      : playbooks.collectsOnly,
  ].join(". ");
}
