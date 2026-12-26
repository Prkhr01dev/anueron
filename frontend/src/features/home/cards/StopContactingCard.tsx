import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../../api/client.ts";
import { Button } from "../../../components/Button.tsx";
import { QueryView } from "../../../components/QueryView.tsx";
import { strings } from "../../../strings/index.ts";
import { describe } from "../../contacts/describe.ts";
import { CONTACTS_KEY } from "../../contacts/queries.ts";
import { StopContacting } from "../../contacts/StopContacting.tsx";
import type { CardOf } from "../assistant.ts";
import { CardFoot, CardFrame } from "./CardFrame.tsx";

const { cards } = strings.home;

type Contact = Schemas["ContactSummary"];

interface StopContactingCardProps {
  card: CardOf<"stop_contacting">;
  onDone: (text: string) => void;
}

export function StopContactingCard({ card, onDone }: StopContactingCardProps) {
  const ids = card.contact_ids;
  const [stopping, setStopping] = useState<[Contact, ...Contact[]] | null>(null);
  const query = useQuery({
    queryKey: [...CONTACTS_KEY, "chosen", ids],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/contacts", { query: { id: ids, limit: 100 }, signal }),
  });
  const people = query.data?.items.filter(({ is_suppressed }) => !is_suppressed) ?? [];
  const [first, ...others] = people;
  const isStopped = query.data !== undefined && !first && query.data.items.length > 0;
  return (
    <>
      <CardFrame
        icon="refused"
        title={card.title}
        done={isStopped && cards.stopped(query.data.items.length)}
        over={query.data?.items.length === 0 ? cards.noneFound : undefined}
      >
        <div className="tool-body">
          <QueryView query={query}>
            {() => (
              <ul className="names">
                {people.map((person) => (
                  <li key={person.id}>{describe(person)}</li>
                ))}
              </ul>
            )}
          </QueryView>
        </div>
        <CardFoot note={cards.stopNote}>
          {first && <Button onClick={() => setStopping([first, ...others])}>{cards.stop}</Button>}
        </CardFoot>
      </CardFrame>
      {stopping && (
        <StopContacting
          people={stopping}
          onStopped={() => onDone(cards.stoppedDone)}
          onClose={() => setStopping(null)}
        />
      )}
    </>
  );
}
