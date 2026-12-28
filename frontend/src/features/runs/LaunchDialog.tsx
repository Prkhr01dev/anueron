import { useQueryClient } from "@tanstack/react-query";
import { api, type Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { navigate } from "../../app/router.tsx";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { toast } from "../../components/toast.ts";
import { formatPaise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { useFreeNote } from "../plan/queries.ts";
import { RUNS_KEY } from "./queries.ts";

const { launch, review } = strings.runs;

interface LaunchDialogProps {
  /** Exactly what was on the screen. The server refuses if anything has changed since. */
  run: Schemas["NewRun"];
  preview: Schemas["RunPreview"];
  onClose: () => void;
}

export function LaunchDialog({ run, preview, onClose }: LaunchDialogProps) {
  const { can_dial, eligible, highest_cost_paise } = preview;
  const client = useQueryClient();
  const freeNote = useFreeNote();
  const refresh = () => client.invalidateQueries({ queryKey: RUNS_KEY });
  return (
    <ConfirmDialog
      title={launch.title(eligible.count)}
      text={can_dial ? launch.phone : launch.browser}
      confirm={can_dial ? review.launch(eligible.count) : review.launchBrowser(eligible.count)}
      send={async () => {
        const { id } = await api("post", "/api/v1/runs", { body: run });
        toast(launch.done);
        navigate(href("/runs/:id", { id }));
      }}
      onSuccess={refresh}
      onError={refresh}
      onClose={onClose}
    >
      <p>{freeNote ?? launch.cost(formatPaise(highest_cost_paise))}</p>
      <label className="checkbox">
        <input type="checkbox" required />
        {launch.notAdvertising}
      </label>
    </ConfirmDialog>
  );
}
