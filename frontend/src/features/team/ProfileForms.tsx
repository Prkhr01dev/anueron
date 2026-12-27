import { useQueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { api, type User } from "../../api/client.ts";
import { SESSION_KEY } from "../../api/queryClient.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { Facts } from "../../components/Facts.tsx";
import { TextField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { toast } from "../../components/toast.ts";
import { strings } from "../../strings/index.ts";
import { usersQuery } from "./queries.ts";
import { SettingsPart } from "./SettingsPart.tsx";

const { profile } = strings.team;

/** Name, email and role of the person who is signed in. */
export function AboutYou() {
  const { name, email, role } = useUser();
  return (
    <SettingsPart title={profile.you} note={profile.youNote}>
      <NameForm
        label={profile.name}
        hint={profile.nameHint}
        saved={name ?? ""}
        maxLength={80}
        autoComplete="name"
        send={(typed) => api("put", "/api/v1/session/profile", { body: { name: typed || null } })}
        change={(typed) => ({ name: typed || null })}
      />
      <Facts
        facts={{
          [strings.session.email]: <Noted note={profile.emailNote}>{email}</Noted>,
          [profile.role]: (
            <Noted note={role === "owner" ? profile.roleNote : profile.askOwner}>
              {strings.session.roles[role]}
            </Noted>
          ),
        }}
      />
    </SettingsPart>
  );
}

export function BusinessSection() {
  const { business_name, role } = useUser();
  if (role !== "owner") {
    return (
      <SettingsPart title={profile.business} note={profile.businessPart}>
        <Facts
          facts={{
            [profile.businessName]: (
              <Noted note={profile.askOwner}>
                <PlainText text={business_name} />
              </Noted>
            ),
          }}
        />
      </SettingsPart>
    );
  }
  return (
    <SettingsPart title={profile.business} note={profile.businessPart}>
      <NameForm
        label={profile.businessName}
        hint={profile.businessHint}
        saved={business_name}
        maxLength={100}
        autoComplete="organization"
        required
        send={(typed) => api("put", "/api/v1/business", { body: { name: typed } })}
        change={(typed) => ({ business_name: typed })}
      />
      <p className="muted small">
        {profile.businessNote} <Link href="/playbooks">{profile.openPlaybooks}</Link>
      </p>
    </SettingsPart>
  );
}

function Noted({ note, children }: { note: string; children: ReactNode }) {
  return (
    <>
      {children}
      <p className="muted small">{note}</p>
    </>
  );
}

interface NameFormProps {
  label: string;
  hint: string;
  saved: string;
  maxLength: number;
  autoComplete: string;
  required?: boolean;
  send: (typed: string) => Promise<unknown>;
  /** What is different about the signed-in person afterwards. */
  change: (typed: string) => Partial<User>;
}

function NameForm({ saved, send, change, ...field }: NameFormProps) {
  const client = useQueryClient();
  const [typed, setTyped] = useState(saved);
  const name = typed.trim();
  const save = useSubmit({
    send: () => send(name),
    onSuccess: () => {
      // The menu shows it too. The server is asked again in case it was changed elsewhere.
      client.setQueryData<User | null>(SESSION_KEY, (user) => user && { ...user, ...change(name) });
      void client.invalidateQueries({ queryKey: SESSION_KEY });
      void client.invalidateQueries({ queryKey: usersQuery.queryKey });
      setTyped(name);
      toast(profile.saved);
    },
  });
  return (
    <Form error={save.error} onSubmit={() => save.submit()}>
      <TextField {...field} value={typed} onChange={setTyped} />
      <Button
        type="submit"
        look="dark"
        isBusy={save.isBusy}
        disabled={name === saved || (field.required === true && name === "")}
      >
        {profile.save}
      </Button>
    </Form>
  );
}
