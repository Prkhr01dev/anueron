import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { SelectField } from "../../components/Field.tsx";
import { Notice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { formatDateTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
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
      <QueryView query={query}>{(playbook) => <Playbook playbook={playbook} />}</QueryView>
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
  return (
    <>
      {isStale && <Notice tone="danger">{playbooks.publishStale}</Notice>}
      <div className="version-bar">
        <div className="filter">
          <SelectField
            label={playbooks.version}
            options={versions.map(({ version, published_at }) => ({
              value: String(version),
              label: playbooks.versionName(version, published_at !== null),
            }))}
            value={String(shown.version)}
            onChange={setChosen}
          />
        </div>
        <p className="muted">
          {shown.published_at
            ? playbooks.publishedAt(formatDateTime(shown.published_at))
            : playbooks.notPublished}
        </p>
        {isOwner && (
          <div className="actions">
            {shown === versions[0] && (
              <Link className="button quiet" href={href("/playbooks/:id/edit", { id })}>
                {playbooks.edit}
              </Link>
            )}
            {shown.published_at === null && (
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
        )}
      </div>
      <SpecView spec={shown.spec} spokenOpening={shown.spoken_opening} />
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
