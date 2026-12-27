import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { Button } from "../../components/Button.tsx";
import { Dialog } from "../../components/Dialog.tsx";
import { TextField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { Icon } from "../../components/Icon.tsx";
import { RadioCards } from "../../components/ui/RadioCards.tsx";
import { strings } from "../../strings/index.ts";
import { INVITATIONS_KEY } from "./queries.ts";

type StaffRole = Schemas["StaffRole"];
type Issued = Schemas["IssuedInvitation"];

const { team, session } = strings;
const ROLES: readonly StaffRole[] = ["manager", "owner"];

/** Closing it drops the link, which is shown only once. */
export function InviteDialog({ onClose }: { onClose: () => void }) {
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<StaffRole>("manager");
  const [issued, setIssued] = useState<Issued | null>(null);
  const client = useQueryClient();
  const invite = useSubmit({
    // The link is a credential. Returning nothing keeps it out of the shared mutation cache,
    // so it is gone as soon as this form leaves the screen.
    send: async () => {
      setIssued(await api("post", "/api/v1/invitations", { body: { email, role } }));
    },
    onSuccess: () => {
      setEmail("");
      return client.invalidateQueries({ queryKey: INVITATIONS_KEY });
    },
  });
  return (
    // Not while the server answers, or the new link would be lost.
    <Dialog title={team.invite} onClose={onClose} isBusy={invite.isBusy}>
      {issued ? (
        <IssuedLink key={issued.id} {...issued} onNext={() => setIssued(null)} />
      ) : (
        <Form error={invite.error} onSubmit={() => invite.submit()}>
          <TextField
            label={session.email}
            type="email"
            autoComplete="off"
            maxLength={254}
            required
            value={email}
            onChange={setEmail}
          />
          <RadioCards
            label={team.role}
            options={ROLES.map((value) => ({
              value,
              label: session.roles[value],
              text: team.roleHints[value],
            }))}
            value={role}
            onChange={setRole}
          />
          <div className="actions">
            <Button isBusy={invite.isBusy} onClick={onClose}>
              {strings.common.cancel}
            </Button>
            <Button type="submit" look="dark" isBusy={invite.isBusy}>
              {team.sendInvite}
            </Button>
          </div>
        </Form>
      )}
    </Dialog>
  );
}

function IssuedLink({ email, link, onNext }: Issued & { onNext: () => void }) {
  const [outcome, setOutcome] = useState<"copied" | "failed" | null>(null);
  async function copy() {
    try {
      await navigator.clipboard.writeText(link);
      setOutcome("copied");
    } catch {
      setOutcome("failed");
    }
  }
  return (
    <div className="stack">
      <p className="text-muted-foreground">{team.linkReady(email)}</p>
      <TextField
        label={team.link}
        readOnly
        // The form that had the focus is gone. This also selects the link.
        autoFocus
        value={link}
        onChange={() => undefined}
        onFocus={(event) => event.target.select()}
      />
      <p role="status" className={outcome === "failed" ? "text-destructive" : "visually-hidden"}>
        {outcome === "failed" ? team.copyFailed : outcome && team.copied}
      </p>
      <div className="actions">
        <Button onClick={onNext}>{team.inviteAnother}</Button>
        <Button look="dark" onClick={() => void copy()}>
          <Icon name={outcome === "copied" ? "check" : "copy"} look="small" />
          {outcome === "copied" ? team.copied : team.copy}
        </Button>
      </div>
    </div>
  );
}
