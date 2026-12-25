import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { Page } from "../../components/Page.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Tag } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";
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
            <ul className="list" aria-label={playbooks.title}>
              {items.map((playbook) => (
                <li key={playbook.id}>
                  <PlaybookRow playbook={playbook} />
                </li>
              ))}
            </ul>
          )
        }
      </QueryView>
    </Page>
  );
}

function PlaybookRow({ playbook }: { playbook: Schemas["PlaybookSummary"] }) {
  const { id, name, published_version, has_draft } = playbook;
  return (
    <Link className="list-row" href={href("/playbooks/:id", { id })}>
      <strong>{name}</strong>
      <span className="row-side">
        {published_version === null ? (
          <Tag text={playbooks.unpublished} />
        ) : (
          <Tag tone="info" text={playbooks.published(published_version)} />
        )}
        {has_draft && <Tag tone="attention" text={playbooks.hasDraft} />}
      </span>
    </Link>
  );
}
