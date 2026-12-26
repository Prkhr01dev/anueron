import type { ReactNode } from "react";
import { href } from "../../../app/match.ts";
import { Link } from "../../../app/router.tsx";
import type { IconName } from "../../../components/Icon.tsx";
import { strings } from "../../../strings/index.ts";
import type { Card } from "../assistant.ts";
import { screenLink } from "../links.ts";
import type { SavedImport } from "../savedImports.ts";
import type { GivenFile } from "../useChat.ts";
import { ApprovalsCard } from "./ApprovalsCard.tsx";
import { CallPlanCard } from "./CallPlanCard.tsx";
import { DraftCard } from "./DraftCard.tsx";
import { ExportCard } from "./ExportCard.tsx";
import { PublishCard } from "./PublishCard.tsx";
import { RowCard } from "./RowCard.tsx";
import { StopContactingCard } from "./StopContactingCard.tsx";
import { UploadCard } from "./UploadCard.tsx";

const { cards, upload } = strings.home;

interface CardViewProps {
  card: Card;
  /** A newer draft of the same playbook follows. */
  isReplaced: boolean;
  given: GivenFile | null;
  /** The name of the file that came with the message, if there was one. */
  fileName: string | null;
  /** What was saved from it already. */
  saved: SavedImport | null;
  onSaved: (saved: SavedImport) => void;
  onDone: (text: string) => void;
}

/** One kind of card each. A kind that this version of the page does not know is not shown. */
export function CardView(props: CardViewProps): ReactNode {
  const { card, isReplaced, given, fileName, saved, onSaved, onDone } = props;
  switch (card.type) {
    case "playbook_draft":
      return <DraftCard card={card} isReplaced={isReplaced} onDone={onDone} />;
    case "publish":
      return <PublishCard card={card} onDone={onDone} />;
    case "approvals":
      return <ApprovalsCard card={card} onDone={onDone} />;
    case "stop_contacting":
      return <StopContactingCard card={card} onDone={onDone} />;
    case "call_plan":
      return <CallPlanCard card={card} />;
    case "upload":
      return (
        <UploadCard
          card={card}
          given={given}
          lostFile={given ? null : fileName}
          saved={saved}
          onSaved={(now) => {
            onSaved(now);
            onDone(upload.imported);
          }}
        />
      );
    case "test_call":
      return (
        <LinkCard
          icon="mic"
          title={card.title}
          note={cards.testNote}
          label={cards.startTest}
          to={`/calls/new?playbook=${encodeURIComponent(card.playbook_id)}`}
        />
      );
    case "stop_run":
      return (
        <LinkCard
          icon="stop"
          title={card.title}
          note={cards.runNote}
          label={cards.openRun}
          to={href("/runs/:id", { id: card.run_id })}
        />
      );
    case "invite":
      return (
        <LinkCard
          icon="team"
          title={card.title}
          note={cards.inviteNote}
          label={cards.invite}
          to="/team"
        />
      );
    case "open":
      return <LinkCard icon="right" title={card.title} label={cards.open} to={screenLink(card)} />;
    case "export":
      return <ExportCard card={card} />;
    default:
      return null;
  }
}

interface LinkCardProps {
  icon: IconName;
  title: string;
  note?: string;
  label: string;
  to: string;
}

function LinkCard({ icon, title, note, label, to }: LinkCardProps) {
  return (
    <RowCard icon={icon} title={title} note={note}>
      <Link className="button quiet" href={to}>
        {label}
      </Link>
    </RowCard>
  );
}
