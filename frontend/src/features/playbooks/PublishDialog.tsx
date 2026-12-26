import { useQueryClient } from "@tanstack/react-query";
import { api, type Schemas } from "../../api/client.ts";
import { isApiError } from "../../api/errors.ts";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { strings } from "../../strings/index.ts";
import { PLAYBOOKS_KEY } from "./queries.ts";

const { playbooks } = strings;

interface PublishDialogProps {
  id: string;
  /** Exactly what was on the screen. The server refuses if it has changed since. */
  seen: Schemas["SeenVersion"];
  onPublished?: () => void;
  onStale: () => void;
  onClose: () => void;
}

export function PublishDialog({ id, seen, onPublished, onStale, onClose }: PublishDialogProps) {
  const { version, revision } = seen;
  const client = useQueryClient();
  const reload = () => client.invalidateQueries({ queryKey: PLAYBOOKS_KEY });
  return (
    <ConfirmDialog
      title={playbooks.publishTitle(version)}
      text={playbooks.publishText}
      confirm={playbooks.publishConfirm(version)}
      send={() =>
        api("post", "/api/v1/playbooks/{playbook_id}/publish", {
          path: { playbook_id: id },
          body: { version, revision },
        })
      }
      onSuccess={async () => {
        await reload();
        onPublished?.();
      }}
      onError={async (error) => {
        if (!isApiError(error, "stale_version")) return;
        await reload();
        onStale();
        onClose();
      }}
      onClose={onClose}
    />
  );
}
