import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { href } from "../../../app/match.ts";
import { Link } from "../../../app/router.tsx";
import { Button } from "../../../components/Button.tsx";
import { ErrorNotice } from "../../../components/Notice.tsx";
import { Tag } from "../../../components/Tag.tsx";
import { strings } from "../../../strings/index.ts";
import { PublishDialog } from "../../playbooks/PublishDialog.tsx";
import { playbookQuery } from "../../playbooks/queries.ts";
import type { CardOf } from "../assistant.ts";
import { CardFoot, CardFrame } from "./CardFrame.tsx";
import { Script } from "./Script.tsx";

const { cards, draft } = strings.home;

interface PublishCardProps {
  card: CardOf<"publish">;
  onDone: (text: string) => void;
}

export function PublishCard({ card, onDone }: PublishCardProps) {
  const { playbook_id: id, version, revision } = card;
  const { data, error } = useQuery(playbookQuery(id));
  const [isPublishing, setIsPublishing] = useState(false);
  const saved = data?.versions.find((each) => each.version === version);
  const isSameDraft = saved?.revision === revision;
  const open = (
    <Link className="button quiet" href={href("/playbooks/:id", { id })}>
      {draft.open}
    </Link>
  );
  return (
    <>
      <CardFrame
        icon="playbooks"
        title={card.title}
        status={<Tag tone="info" text={draft.notPublished} />}
        done={saved?.published_at && draft.published(saved.spec.name, version)}
      >
        <div className="tool-body">
          <ErrorNotice error={error} />
          {saved && isSameDraft && <Script spec={saved.spec} spoken={saved.spoken_opening} />}
        </div>
        <CardFoot note={!data || isSameDraft ? draft.untilPublished : cards.publishChanged}>
          {open}
          {saved && isSameDraft && (
            <Button look="dark" onClick={() => setIsPublishing(true)}>
              {draft.publish(version)}
            </Button>
          )}
        </CardFoot>
      </CardFrame>
      {isPublishing && (
        <PublishDialog
          id={id}
          seen={{ version, revision }}
          onPublished={() => onDone(draft.publishedDone)}
          // The query has the newer draft by then, and the text above says so.
          onStale={() => undefined}
          onClose={() => setIsPublishing(false)}
        />
      )}
    </>
  );
}
