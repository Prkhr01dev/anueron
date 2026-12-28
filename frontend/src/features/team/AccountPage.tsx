import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client.ts";
import { forgetUser } from "../../api/queryClient.ts";
import { Button } from "../../components/Button.tsx";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { Page } from "../../components/Page.tsx";
import { Avatar } from "../../components/ui/Avatar.tsx";
import { Badge } from "../../components/ui/Badge.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { useUser } from "../../app/user.ts";
import { strings } from "../../strings/index.ts";
import { ManagerNumbers } from "./ManagerNumber.tsx";
import { PasswordForm } from "./PasswordForm.tsx";
import { AboutYou, BusinessSection } from "./ProfileForms.tsx";
import { SettingsPart } from "./SettingsPart.tsx";

const { team } = strings;

export function AccountPage() {
  return (
    <Page title={team.profile.title}>
      <div className="grid max-w-4xl gap-7">
        <Who />
        <AboutYou />
        <BusinessSection />
        <ManagerNumbers />
        <PasswordForm />
        <SignOutEverywhere />
      </div>
    </Page>
  );
}

function Who() {
  const { name, email, role, business_name } = useUser();
  return (
    <header className="flex items-center gap-4">
      <Avatar name={name ?? email} size="lg" />
      <div className="grid min-w-0 gap-1">
        <p className="font-heading text-2xl leading-tight wrap-anywhere">
          <PlainText text={name ?? email} />
        </p>
        <p className="flex flex-wrap items-center gap-2 wrap-anywhere text-muted-foreground">
          <Badge variant="info">{strings.session.roles[role]}</Badge>
          <PlainText text={business_name} />
        </p>
      </div>
    </header>
  );
}

function SignOutEverywhere() {
  const [isAsking, setIsAsking] = useState(false);
  const client = useQueryClient();
  return (
    <SettingsPart title={team.sessions} note={team.everywhereIntro}>
      <div>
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
    </SettingsPart>
  );
}
