import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api } from "../../api/client.ts";
import { isApiError, problemsOf } from "../../api/errors.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { moveFocus } from "../../app/announce.ts";
import { Button } from "../../components/Button.tsx";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { TextField } from "../../components/Field.tsx";
import { isUnnamed } from "../../components/initials.ts";
import { ErrorNotice, Notice } from "../../components/Notice.tsx";
import { SavedNote } from "../../components/SavedNote.tsx";
import { strings } from "../../strings/index.ts";
import { PROPOSALS_KEY } from "../approvals/queries.ts";
import { CALLS_KEY } from "../calls/queries.ts";
import { DASHBOARD_KEY } from "../dashboard/queries.ts";
import { ORDERS_KEY } from "../orders/queries.ts";
import { CONTACTS_KEY } from "./queries.ts";

const { naming } = strings;
/** The same limit as the server's. */
const LONGEST_NAME = 120;
/** Everything that shows a person's name. */
const NAMED = [CONTACTS_KEY, CALLS_KEY, PROPOSALS_KEY, ORDERS_KEY, DASHBOARD_KEY];

interface NameFormProps {
  /** The contact. */
  id: string;
  /** What stands on the screen. Null, or the server's words for a number, when there is none. */
  name: string | null;
  /** The person in words that always work, such as "Number ending 1574". */
  who: string;
  /** Takes the focus once the name is saved. */
  titleId: string;
  /** Where a name that is there already can be corrected. */
  mayChange?: boolean;
  /** Where it can also be taken away. */
  mayRemove?: boolean;
  onSaved?: () => void;
}

function save(id: string, name: string | null, seen: string | null) {
  return api("put", "/api/v1/contacts/{contact_id}/name", {
    path: { contact_id: id },
    body: { name, seen_name: seen },
  });
}

/** A button that becomes a field in its own place. A name says nothing about consent. */
export function NameForm({
  id,
  name,
  who,
  titleId,
  mayChange = false,
  mayRemove = false,
  onSaved,
}: NameFormProps) {
  const client = useQueryClient();
  const [isOpen, setIsOpen] = useState(false);
  const [isRemoving, setIsRemoving] = useState(false);
  const [result, setResult] = useState("");
  const button = useRef<HTMLButtonElement>(null);
  const seen = isUnnamed(name) ? null : name;
  const refresh = () =>
    Promise.all(NAMED.map((queryKey) => client.invalidateQueries({ queryKey })));

  function finish(text: string): void {
    onSaved?.();
    void refresh();
    setIsOpen(false);
    setResult(text);
    moveFocus(titleId);
  }

  if (isOpen) {
    return (
      <OpenForm
        id={id}
        seen={seen}
        who={who}
        onSaved={() => finish(naming.saved)}
        onLoad={async () => {
          await refresh();
          setIsOpen(false);
          moveFocus(titleId);
        }}
        onClose={() => {
          setIsOpen(false);
          setTimeout(() => button.current?.focus(), 0);
        }}
      />
    );
  }
  return (
    <span className="name-buttons">
      <SavedNote text={result} />
      {(seen === null || mayChange) && (
        <Button
          ref={button}
          size="small"
          onClick={() => {
            setResult("");
            setIsOpen(true);
          }}
        >
          {seen === null ? naming.add : naming.change}
          <span className="visually-hidden">: {seen ?? who}</span>
        </Button>
      )}
      {seen !== null && mayRemove && (
        <Button
          size="small"
          look="bare"
          onClick={() => {
            setResult("");
            setIsRemoving(true);
          }}
        >
          {naming.remove}
        </Button>
      )}
      {isRemoving && (
        <ConfirmDialog
          title={naming.removeTitle}
          text={naming.removeText(who)}
          confirm={naming.remove}
          isDestructive
          send={() => save(id, null, seen)}
          onSuccess={() => finish(naming.removed)}
          onError={refresh}
          onClose={() => setIsRemoving(false)}
        />
      )}
    </span>
  );
}

interface OpenFormProps {
  id: string;
  seen: string | null;
  who: string;
  onSaved: () => void;
  onLoad: () => Promise<void>;
  onClose: () => void;
}

function OpenForm({ id, seen, who, onSaved, onLoad, onClose }: OpenFormProps) {
  const [text, setText] = useState(seen ?? "");
  /** What stood there when it opened. A refresh meanwhile must not make it look as if it was read. */
  const [opened] = useState(seen);
  const field = useRef<HTMLInputElement>(null);
  const { submit, isBusy, error } = useSubmit({
    send: (name: string) => save(id, name, opened),
    onSuccess: onSaved,
  });
  const load = useSubmit({ send: onLoad });
  useEffect(() => field.current?.focus(), []);
  const wanted = text.trim();
  const isStale = isApiError(error, "stale_version");
  const problem = [...problemsOf(error).values()][0];
  return (
    <form
      className="name-form"
      aria-label={naming.of(who)}
      onSubmit={(event) => {
        event.preventDefault();
        if (wanted && !isStale) submit(wanted);
      }}
      onKeyDown={(event) => {
        if (event.key !== "Escape") return;
        // Or it would also close the drawer around it.
        event.preventDefault();
        event.stopPropagation();
        if (!isBusy) onClose();
      }}
    >
      <TextField
        ref={field}
        label={naming.label}
        hint={naming.hint}
        problem={problem}
        value={text}
        onChange={setText}
        maxLength={LONGEST_NAME}
        autoComplete="off"
      />
      {isStale ? (
        <Notice tone="attention">{naming.stale}</Notice>
      ) : (
        !problem && <ErrorNotice error={error} />
      )}
      <div className="actions">
        {isStale ? (
          <Button look="dark" isBusy={load.isBusy} onClick={() => load.submit()}>
            {naming.load}
          </Button>
        ) : (
          <Button type="submit" look="dark" isBusy={isBusy || !wanted}>
            {naming.save}
          </Button>
        )}
        <Button look="bare" onClick={onClose} isBusy={isBusy}>
          {strings.common.cancel}
        </Button>
        {!wanted && <span className="faint small">{naming.empty}</span>}
      </div>
    </form>
  );
}
