import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { urlOf } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { EmptyState } from "../../components/EmptyState.tsx";
import { Icon, type IconName } from "../../components/Icon.tsx";
import { InPages } from "../../components/InPages.tsx";
import { Page } from "../../components/Page.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { RowMenu, type MenuItem } from "../../components/RowMenu.tsx";
import { Tag } from "../../components/Tag.tsx";
import { Badge } from "../../components/ui/Badge.tsx";
import { humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import type { Spec } from "./draft.ts";
import { Lately } from "./Lately.tsx";
import { DIRECTION_ICONS } from "./looks.ts";
import { playbooksQuery } from "./queries.ts";

const { playbooks } = strings;

/** Home opens a new conversation. The assistant drafts a playbook in it. */
const NEW_CHAT = "/home?new=1";

export function PlaybooksPage() {
  const query = useQuery(playbooksQuery);
  const isOwner = useUser().role === "owner";
  return (
    <Page
      title={playbooks.title}
      intro={isOwner ? playbooks.addHint : playbooks.intro}
      aside={
        // With none yet, the empty page has the button.
        isOwner &&
        query.data?.length !== 0 && (
          <Link className="button dark" href={NEW_CHAT}>
            {playbooks.add}
          </Link>
        )
      }
    >
      <QueryView query={query} loading={<Loading />}>
        {(items) =>
          items.length === 0 ? (
            <EmptyState
              icon="playbooks"
              title={playbooks.empty}
              text={isOwner ? playbooks.emptyHint : playbooks.emptyForOthers}
            >
              {isOwner && (
                <Link className="button dark" href={NEW_CHAT}>
                  {playbooks.describe}
                </Link>
              )}
            </EmptyState>
          ) : (
            // Each card asks for its own numbers, so only those on the screen are drawn.
            <InPages label={playbooks.title} rows={items} size={10}>
              {(shown) => (
                <ul
                  className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,22rem),1fr))] gap-4"
                  aria-label={playbooks.title}
                >
                  {shown.map((playbook) => (
                    <PlaybookCard key={playbook.id} playbook={playbook} />
                  ))}
                </ul>
              )}
            </InPages>
          )
        }
      </QueryView>
    </Page>
  );
}

function Loading() {
  return (
    <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,22rem),1fr))] gap-4">
      {[1, 2, 3].map((card) => (
        <div key={card} className="card bones h-72" />
      ))}
    </div>
  );
}

function PlaybookCard({ playbook }: { playbook: Schemas["PlaybookSummary"] }) {
  const { id, name, published_version, has_draft, spec } = playbook;
  const isOwner = useUser().role === "owner";
  const view = href("/playbooks/:id", { id });
  const isPublished = published_version !== null;
  const items: MenuItem[] = [
    { label: has_draft ? playbooks.openDraft : playbooks.open, icon: "eye", href: view },
    {
      label: playbooks.tryCall,
      icon: "mic",
      href: urlOf("/calls/new", { query: { playbook: id } }),
    },
    ...(isOwner
      ? [
          {
            label: playbooks.edit,
            icon: "edit" as const,
            href: href("/playbooks/:id/edit", { id }),
          },
        ]
      : []),
  ];
  return (
    <li className="group relative flex min-w-0 flex-col rounded-2xl border bg-background transition-colors duration-150 hover:border-edge">
      <div className="flex flex-1 flex-col gap-3 p-5">
        <div className="flex items-start gap-3">
          <span className="inline-flex size-10 shrink-0 items-center justify-center rounded-lg bg-info text-info-foreground">
            <Icon name={spec ? DIRECTION_ICONS[spec.direction] : "playbooks"} />
          </span>
          <div className="min-w-0 flex-1">
            <h2 className="text-xl">
              {/* It reaches over the whole card. */}
              <Link
                className="no-underline after:absolute after:inset-0 after:rounded-2xl"
                href={view}
              >
                {name}
              </Link>
            </h2>
            {spec && (
              <p className="text-sm text-muted-foreground">
                {playbooks.directions[spec.direction]}
              </p>
            )}
          </div>
          <div className="relative z-1 -mt-1 -mr-2">
            <RowMenu name={name} items={items} />
          </div>
        </div>
        <div className="flex flex-wrap gap-x-4 gap-y-1">
          {isPublished ? (
            <Tag tone="good" text={playbooks.published(published_version)} />
          ) : (
            <Tag text={playbooks.unpublished} />
          )}
          {has_draft && <Tag tone="attention" icon="edit" text={playbooks.hasDraft} />}
        </div>
        {spec && (
          <>
            <p className="line-clamp-2 text-muted-foreground">
              <PlainText text={spec.goal} />
            </p>
            <Outline spec={spec} />
          </>
        )}
      </div>
      {isPublished && (
        <div className="border-t px-5 py-3">
          <Lately id={id} />
        </div>
      )}
    </li>
  );
}

/** What it asks, what comes of it and who decides, one under the other. */
function Outline({ spec }: { spec: Spec }) {
  const { fields, actions = [], languages } = spec;
  const lines: { icon: IconName; text: string }[] = [
    { icon: "message", text: playbooks.asks(fields.length) },
    ...(actions.length === 0
      ? [{ icon: "file" as const, text: playbooks.collectsOnly }]
      : actions.map(({ use, approve }) => ({
          icon: "approvals" as const,
          text: `${humanise(use)}. ${playbooks.decides[approve]}`,
        }))),
  ];
  return (
    <div className="mt-auto grid gap-3 pt-1">
      <ul className="grid gap-1.5">
        {lines.map(({ icon, text }) => (
          <li key={text} className="flex items-start gap-2.5">
            <span className="mt-0.5 text-faint">
              <Icon name={icon} look="small" />
            </span>
            {text}
          </li>
        ))}
      </ul>
      <ul className="flex flex-wrap gap-1.5" aria-label={playbooks.spokenLanguages}>
        {languages.map((language) => (
          <li key={language}>
            <Badge variant="muted">{playbooks.languages[language]}</Badge>
          </li>
        ))}
      </ul>
    </div>
  );
}
