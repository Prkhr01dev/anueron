import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { isApiError, problemsOf } from "../../api/errors.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { href } from "../../app/match.ts";
import { navigate } from "../../app/router.tsx";
import { useLeaveGuard } from "../../app/useLeaveGuard.tsx";
import { Button } from "../../components/Button.tsx";
import { ErrorNotice, Notice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";
import { ActionFields } from "./ActionFields.tsx";
import { ConversationFields } from "./ConversationFields.tsx";
import { draftFrom, isChanged, specFrom, type Draft } from "./draft.ts";
import { PARTS } from "./parts.ts";
import { PartsMenu } from "./PartsMenu.tsx";
import { PLAYBOOKS_KEY } from "./queries.ts";
import { QuestionFields } from "./QuestionFields.tsx";

const { playbooks } = strings;
/** As long as a question takes to unfold. */
const UNFOLD_MS = 220;

export interface DraftPartProps {
  draft: Draft;
  onChange: (part: Partial<Draft>) => void;
  /** Why the server refused the last save, by field. */
  problems: ReadonlyMap<string, string>;
}

interface DraftFormProps {
  id: string;
  /** What the person started from. Its version and revision go back with every save. */
  base: Schemas["VersionDetail"];
  loadLatest: { submit: () => void; isBusy: boolean; error: Error | null };
}

export function DraftForm({ id, base, loadLatest }: DraftFormProps) {
  const [draft, setDraft] = useState(() => draftFrom(base.spec));
  const [stage, setStage] = useState<"editing" | "saved" | "refreshed">("editing");
  const client = useQueryClient();
  const save = useSubmit({
    send: () =>
      api("put", "/api/v1/playbooks/{playbook_id}/draft", {
        path: { playbook_id: id },
        body: {
          version: base.version,
          revision: base.revision,
          spec: specFrom(base.spec.key, draft),
        },
      }),
    onSuccess: async () => {
      setStage("saved");
      await client.invalidateQueries({ queryKey: PLAYBOOKS_KEY });
      setStage("refreshed");
    },
  });
  const isDirty = isChanged(draft, base.spec);
  const leaveQuestion = useLeaveGuard(stage === "editing" && isDirty);
  // Not in `onSuccess`: that also runs for someone who left, and would pull them back here.
  useEffect(() => {
    if (stage === "refreshed") navigate(href("/playbooks/:id", { id }));
  }, [stage, id]);
  const problems = problemsOf(save.error);
  const form = useRef<HTMLFormElement>(null);
  // The button is at the end of a long form, and the field can be far above it.
  useEffect(() => {
    if (!save.error) return;
    // A folded question that holds the field opens first.
    const timer = setTimeout(
      () => form.current?.querySelector<HTMLElement>("[aria-invalid]")?.focus(),
      UNFOLD_MS,
    );
    return () => clearTimeout(timer);
  }, [save.error]);
  const isStale = isApiError(save.error, "stale_version");
  const change = (part: Partial<Draft>) => setDraft((before) => ({ ...before, ...part }));
  return (
    <>
      {leaveQuestion}
      <div className="grid max-w-5xl items-start gap-8 lg:grid-cols-[11rem_minmax(0,1fr)]">
        <PartsMenu parts={PARTS} />
        <form
          ref={form}
          className="has-save-bar grid min-w-0 gap-5"
          onSubmit={(event) => {
            event.preventDefault();
            save.submit();
          }}
        >
          <p className="text-muted-foreground">
            {base.published_at
              ? playbooks.newVersion(base.version)
              : playbooks.sameDraft(base.version)}
          </p>
          <ConversationFields draft={draft} onChange={change} problems={problems} />
          <QuestionFields draft={draft} onChange={change} problems={problems} />
          <ActionFields draft={draft} onChange={change} />
          {/* Always in sight, with why it was refused: the form is long. */}
          <div className="sticky bottom-[calc(var(--phone-bar)+0.75rem)] z-10 grid gap-3 rounded-xl border bg-background p-3 shadow-lg/10">
            {isStale ? (
              <>
                <Notice tone="danger">{playbooks.stale}</Notice>
                <ErrorNotice error={loadLatest.error} />
                <Button isBusy={loadLatest.isBusy} onClick={() => loadLatest.submit()}>
                  {playbooks.loadLatest}
                </Button>
              </>
            ) : (
              <>
                <ErrorNotice error={save.error} />
                <div className="flex items-center justify-between gap-4 pl-2">
                  <p className="text-sm text-muted-foreground" role="status">
                    {isDirty ? playbooks.unsaved : playbooks.allSaved}
                  </p>
                  <Button type="submit" look="dark" isBusy={save.isBusy} disabled={!isDirty}>
                    {playbooks.save}
                  </Button>
                </div>
              </>
            )}
          </div>
        </form>
      </div>
    </>
  );
}
