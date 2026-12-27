import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { href } from "../../app/match.ts";
import { Page } from "../../components/Page.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { strings } from "../../strings/index.ts";
import { DraftForm } from "./DraftForm.tsx";
import { playbookQuery } from "./queries.ts";

type Playbook = Schemas["PlaybookDetail"];

const { playbooks } = strings;

export function EditPlaybookPage({ id }: { id: string }) {
  const query = useQuery(playbookQuery(id));
  return (
    <Page
      title={query.data ? playbooks.editTitle(query.data.name) : playbooks.edit}
      back={{ href: href("/playbooks/:id", { id }), label: strings.common.back }}
    >
      <QueryView
        query={query}
        missing={{ name: playbooks.playbook, list: { href: "/playbooks", label: playbooks.title } }}
      >
        {(playbook) => <Editor loaded={playbook} />}
      </QueryView>
    </Page>
  );
}

/** Keeps the version it opened with. A refresh in the background must not replace typed text. */
function Editor({ loaded }: { loaded: Playbook }) {
  const [playbook, setPlaybook] = useState(loaded);
  const client = useQueryClient();
  const loadLatest = useSubmit({
    send: () => client.query({ ...playbookQuery(playbook.id), staleTime: 0 }),
    onSuccess: setPlaybook,
  });
  const latest = playbook.versions[0];
  if (!latest) return null;
  return (
    <DraftForm
      key={`${latest.version}.${latest.revision}`}
      id={playbook.id}
      base={latest}
      loadLatest={loadLatest}
    />
  );
}
