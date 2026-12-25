import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client.ts";
import { forgetUser } from "../../api/queryClient.ts";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { Page } from "../../components/Page.tsx";
import { Section } from "../../components/Section.tsx";
import { strings } from "../../strings/index.ts";
import { PasswordForm } from "./PasswordForm.tsx";

const { team } = strings;

export function AccountPage() {
  return (
    <Page title={team.account} intro={useUser().email}>
      <PasswordForm />
      <SignOutEverywhere />
    </Page>
  );
}

function SignOutEverywhere() {
  const [isAsking, setIsAsking] = useState(false);
  const client = useQueryClient();
  return (
    <Section title={team.everywhere}>
      <div className="stack">
        <p>{team.everywhereIntro}</p>
        <Button onClick={() => setIsAsking(true)}>{team.everywhere}</Button>
      </div>
      {isAsking && (
        <ConfirmDialog
          title={team.everywhereTitle}
          text={team.everywhereText}
          confirm={team.everywhere}
          send={() => api("delete", "/api/v1/session/all")}
          onSuccess={() => forgetUser(client)}
          onClose={() => setIsAsking(false)}
        />
      )}
    </Section>
  );
}
