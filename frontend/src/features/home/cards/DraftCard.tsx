import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../../api/client.ts";
import { useSubmit } from "../../../api/useSubmit.ts";
import { href } from "../../../app/match.ts";
import { Link } from "../../../app/router.tsx";
import { useUser } from "../../../app/user.ts";
import { Button } from "../../../components/Button.tsx";
import { ErrorNotice, Notice } from "../../../components/Notice.tsx";
import { Tag } from "../../../components/Tag.tsx";
import { strings } from "../../../strings/index.ts";
import { PublishDialog } from "../../playbooks/PublishDialog.tsx";
import { PLAYBOOKS_KEY, playbookQuery, playbooksQuery } from "../../playbooks/queries.ts";
import type { CardOf } from "../assistant.ts";
import { draftStateOf, type DraftState } from "../draftState.ts";
import { CardFoot, CardFrame } from "./CardFrame.tsx";
import { Script } from "./Script.tsx";

const { draft } = strings.home;

interface DraftCardProps {
  card: CardOf<"playbook_draft">;
  isReplaced: boolean;
  onDone: (text: string) => void;
}

export function DraftCard({ card, isReplaced, onDone }: DraftCardProps) {
  const { spec, problems } = card;
  const isOwner = useUser().role === "owner";
  const client = useQueryClient();
  const list = useQuery(playbooksQuery);
  const id = card.playbook_id ?? list.data?.find(({ key }) => key === spec.key)?.id;
  const saved = useQuery({ ...playbookQuery(id ?? ""), enabled: id !== undefined });
  const isKnown = id === undefined ? list.isSuccess : saved.isSuccess;
  const state = draftStateOf(card, saved.data?.versions);
  const [isPublishing, setIsPublishing] = useState(false);
  const save = useSubmit({
    send: () => saveDraft(card),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: PLAYBOOKS_KEY });
      onDone(draft.savedDone);
    },
  });
  return (
    <>
      <CardFrame
        icon="playbooks"
        title={card.title}
        status={isKnown && <Tag tone="info" text={isSaved(state) ? draft.isSaved : draft.isNew} />}
        done={state.name === "published" && draft.published(spec.name, state.version.version)}
        over={isKnown ? reasonItIsOver(state, isReplaced) : undefined}
      >
        <div className="tool-body">
          <Script spec={spec} spoken={isSaved(state) ? state.version.spoken_opening : undefined} />
          {problems.length > 0 && !isSaved(state) && (
            <Notice tone="attention">
              <p>
                <strong>{draft.problems}</strong>
              </p>
              <ul className="bullets">
                {problems.map((problem) => (
                  <li key={problem}>{problem}</li>
                ))}
              </ul>
            </Notice>
          )}
          <ErrorNotice error={list.error ?? saved.error} />
          <ErrorNotice error={save.error} />
        </div>
        <CardFoot
          note={
            !isOwner
              ? draft.ownerOnly
              : isSaved(state)
                ? draft.saved(state.version.version)
                : draft.notSaved
          }
        >
          {isSaved(state) && id !== undefined && (
            <>
              {isOwner && (
                <Link className="button quiet" href={href("/playbooks/:id/edit", { id })}>
                  {draft.edit}
                </Link>
              )}
              {isOwner && (
                <Button look="dark" onClick={() => setIsPublishing(true)}>
                  {draft.publish(state.version.version)}
                </Button>
              )}
            </>
          )}
          {isKnown && state.name === "new" && isOwner && (
            <Button look="dark" isBusy={save.isBusy} onClick={() => save.submit()}>
              {draft.save}
            </Button>
          )}
        </CardFoot>
      </CardFrame>
      {isPublishing && id !== undefined && isSaved(state) && (
        <PublishDialog
          id={id}
          seen={state.version}
          onPublished={() => onDone(draft.publishedDone)}
          // The saved playbook is newer by then, so the card says that this is over.
          onStale={() => undefined}
          onClose={() => setIsPublishing(false)}
        />
      )}
    </>
  );
}

function isSaved(state: DraftState): state is Extract<DraftState, { name: "saved" }> {
  return state.name === "saved";
}

function reasonItIsOver({ name }: DraftState, isReplaced: boolean): string | undefined {
  if (name === "published") return undefined;
  if (isReplaced) return draft.replaced;
  return name === "changed" ? draft.changed : undefined;
}

function saveDraft({ playbook_id, based_on, spec }: CardOf<"playbook_draft">): Promise<unknown> {
  if (playbook_id === null || based_on === null) {
    return api("post", "/api/v1/playbooks", { body: spec });
  }
  const { version, revision } = based_on;
  return api("put", "/api/v1/playbooks/{playbook_id}/draft", {
    path: { playbook_id },
    body: { version, revision, spec },
  });
}
