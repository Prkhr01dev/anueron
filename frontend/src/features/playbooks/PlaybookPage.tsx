import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { urlOf, type Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { SelectField } from "../../components/Field.tsx";
import { Icon } from "../../components/Icon.tsx";
import { Notice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Tag } from "../../components/Tag.tsx";
import { Badge } from "../../components/ui/Badge.tsx";
import {
  Frame,
  FrameFooter,
  FrameHeader,
  FramePanel,
  FrameTitle,
} from "../../components/ui/Frame.tsx";
import { formatDateTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { phoneLinesQuery } from "../team/phoneLines.ts";
import type { Spec } from "./draft.ts";
import { Lately } from "./Lately.tsx";
import { DIRECTION_ICONS } from "./looks.ts";
import { PublishDialog } from "./PublishDialog.tsx";
import { playbookQuery } from "./queries.ts";
import { SpecView } from "./SpecView.tsx";

type Version = Schemas["VersionDetail"];

const { playbooks } = strings;

export function PlaybookPage({ id }: { id: string }) {
  const query = useQuery(playbookQuery(id));
  return (
    <Page
      title={query.data?.name ?? playbooks.title}
      back={{ href: "/playbooks", label: playbooks.title }}
    >
      <QueryView
        query={query}
        missing={{ name: playbooks.playbook, list: { href: "/playbooks", label: playbooks.title } }}
      >
        {(playbook) => <Playbook playbook={playbook} />}
      </QueryView>
    </Page>
  );
}

function Playbook({ playbook }: { playbook: Schemas["PlaybookDetail"] }) {
  const { id, versions } = playbook;
  const [chosen, setChosen] = useState("");
  // Kept as it was when the dialog opened, so a refresh cannot swap what is being published.
  const [publishing, setPublishing] = useState<Version | null>(null);
  const [isStale, setIsStale] = useState(false);
  const isOwner = useUser().role === "owner";
  // Newest first, so the latest version shows until the person picks another.
  const shown = versions.find(({ version }) => String(version) === chosen) ?? versions[0];
  if (!shown) return null;
  const { spec, published_at } = shown;
  return (
    <>
      {isStale && <Notice tone="danger">{playbooks.publishStale}</Notice>}
      <header className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
        <div className="grid max-w-2xl min-w-0 flex-1 basis-80 gap-2">
          <p className="flex items-center gap-2 font-medium text-info-foreground">
            <Icon name={DIRECTION_ICONS[spec.direction]} look="small" />
            {playbooks.directions[spec.direction]}
          </p>
          <p className="font-heading text-[1.75rem] leading-tight tracking-tight text-balance wrap-anywhere max-sm:text-2xl">
            <PlainText text={spec.goal} />
          </p>
        </div>
        <div className="flex flex-wrap gap-2 max-sm:w-full max-sm:*:flex-1">
          {isOwner && shown === versions[0] && (
            <Link className="button quiet" href={href("/playbooks/:id/edit", { id })}>
              {playbooks.edit}
            </Link>
          )}
          <Link
            className={isOwner && !published_at ? "button quiet" : "button dark"}
            href={urlOf("/calls/new", { query: { playbook: id } })}
          >
            {playbooks.tryCall}
          </Link>
          {isOwner && !published_at && (
            <Button
              look="dark"
              onClick={() => {
                setIsStale(false);
                setPublishing(shown);
              }}
            >
              {playbooks.publish}
            </Button>
          )}
        </div>
      </header>
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <SpecView spec={spec} spokenOpening={shown.spoken_opening} />
        <div className="grid gap-5 sm:max-lg:grid-cols-2">
          <Frame>
            <FrameHeader>
              <FrameTitle>{playbooks.version}</FrameTitle>
              {published_at ? (
                <Tag tone="good" text={playbooks.isPublished} />
              ) : (
                <Tag tone="attention" icon="edit" text={playbooks.hasDraft} />
              )}
            </FrameHeader>
            <FramePanel className="grid gap-3">
              <SelectField
                label={playbooks.shownVersion}
                options={versions.map(({ version, published_at }) => ({
                  value: String(version),
                  label: playbooks.versionName(version, published_at !== null),
                }))}
                value={String(shown.version)}
                onChange={setChosen}
              />
              <p className="text-sm text-muted-foreground">
                {published_at
                  ? playbooks.publishedAt(formatDateTime(published_at))
                  : playbooks.notPublished}
              </p>
              {versions.some((each) => each.published_at) && (
                <div className="border-t pt-3">
                  <Lately id={id} />
                </div>
              )}
            </FramePanel>
            <FrameFooter>{playbooks.versionsNote}</FrameFooter>
          </Frame>
          <AboutCalls id={id} spec={spec} />
        </div>
      </div>
      {publishing && (
        <PublishDialog
          id={id}
          seen={publishing}
          onStale={() => setIsStale(true)}
          onClose={() => setPublishing(null)}
        />
      )}
    </>
  );
}

/** Who it speaks as, in which languages, and when it stops and hands over. */
function AboutCalls({ id, spec }: { id: string; spec: Spec }) {
  return (
    <Frame>
      <FrameHeader>
        <FrameTitle>{playbooks.aboutCalls}</FrameTitle>
      </FrameHeader>
      <FramePanel className="grid gap-4">
        <div>
          <h3 className="text-sm font-medium text-muted-foreground">{playbooks.speaksFor}</h3>
          <p className="font-medium wrap-anywhere">
            <PlainText text={spec.business_name} />
          </p>
        </div>
        <div>
          <h3 className="mb-1.5 text-sm font-medium text-muted-foreground">
            {playbooks.spokenLanguages}
          </h3>
          <ul className="flex flex-wrap gap-1.5">
            {spec.languages.map((language) => (
              <li key={language}>
                <Badge>{playbooks.languages[language]}</Badge>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3 className="mb-1.5 text-sm font-medium text-muted-foreground">{playbooks.handOver}</h3>
          <ul className="grid gap-1.5">
            {spec.hand_over_when.map((reason) => (
              <li key={reason} className="flex items-start gap-2">
                <span className="mt-0.5 text-faint">
                  <Icon name="contacts" look="small" />
                </span>
                <span className="min-w-0 wrap-anywhere">
                  <PlainText text={reason} />
                </span>
              </li>
            ))}
          </ul>
        </div>
        <Numbers playbookId={id} />
      </FramePanel>
    </Frame>
  );
}

/** Which of our numbers it answers. Only owners may see them, and most playbooks have none. */
function Numbers({ playbookId }: { playbookId: string }) {
  const isOwner = useUser().role === "owner";
  const { data = [] } = useQuery({ ...phoneLinesQuery, enabled: isOwner });
  const lines = data.filter(({ playbook_id }) => playbook_id === playbookId);
  if (!isOwner || lines.length === 0) return null;
  return (
    <div className="border-t pt-4">
      {lines.map(({ id, phone_last4, manager_phone_last4 }) => (
        <p key={id}>{playbooks.answersNumber(phone_last4, manager_phone_last4)}</p>
      ))}
      <Link href="/account">{playbooks.changeNumber}</Link>
    </div>
  );
}
