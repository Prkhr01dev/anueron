import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { Button } from "../../components/Button.tsx";
import { SelectField, TextField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { Notice } from "../../components/Notice.tsx";
import { Section } from "../../components/Section.tsx";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { invitationsQuery } from "./queries.ts";

type StaffRole = Schemas["StaffRole"];
type Issued = Schemas["IssuedInvitation"];

const { team, session } = strings;
const ROLES: Record<StaffRole, string> = {
  manager: session.roles.manager,
  owner: session.roles.owner,
};

export function InviteForm() {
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
      return client.invalidateQueries(invitationsQuery);
    },
  });
  return (
    <Section title={team.invite}>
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
        <SelectField
          label={team.role}
          options={Object.entries(ROLES).map(([value, label]) => ({ value, label }))}
          value={role}
          onChange={(value) => setRole(knownKey(ROLES, value) ?? "manager")}
        />
        <Button type="submit" look="dark" isBusy={invite.isBusy}>
          {team.sendInvite}
        </Button>
      </Form>
      {issued && <IssuedLink key={issued.id} {...issued} />}
    </Section>
  );
}

function IssuedLink({ email, link }: Issued) {
  const [outcome, setOutcome] = useState("");
  async function copy() {
    try {
      await navigator.clipboard.writeText(link);
      setOutcome(team.copied);
    } catch {
      setOutcome(team.copyFailed);
    }
  }
  return (
    <div className="stack">
      <Notice>{team.linkReady(email)}</Notice>
      <TextField
        label={team.link}
        readOnly
        value={link}
        onChange={() => undefined}
        onFocus={(event) => event.target.select()}
      />
      <Button onClick={() => void copy()}>{team.copy}</Button>
      <p role="status">{outcome}</p>
    </div>
  );
}
