import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client.ts";
import { forgetUser } from "../../api/queryClient.ts";
import { Button } from "../../components/Button.tsx";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { Page } from "../../components/Page.tsx";
import { Section } from "../../components/Section.tsx";
import { strings } from "../../strings/index.ts";
import { PasswordForm } from "./PasswordForm.tsx";
import { AboutYou, BusinessSection } from "./ProfileForms.tsx";

const { team } = strings;

export function AccountPage() {
  return (
    <Page title={team.profile.title}>
      <div className="column narrow">
        <AboutYou />
        <BusinessSection />
        <PasswordForm />
        <SignOutEverywhere />
      </div>
    </Page>
  );
}

function SignOutEverywhere() {
  const [isAsking, setIsAsking] = useState(false);
  const client = useQueryClient();
  return (
    <Section title={team.sessions}>
      <div className="setting">
        <div>
          <strong>{team.everywhere}</strong>
          <p className="muted small">{team.everywhereIntro}</p>
        </div>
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
