import { useQueryClient } from "@tanstack/react-query";
import { api, type Schemas } from "../../api/client.ts";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { toast } from "../../components/toast.ts";
import { strings } from "../../strings/index.ts";
import { describe } from "./describe.ts";
import { CONTACTS_KEY } from "./queries.ts";

const { contacts } = strings;

interface StopContactingProps {
  /** Chosen when this opened: a refreshed list must not change who it is about. */
  people: readonly [Schemas["ContactSummary"], ...Schemas["ContactSummary"][]];
  onStopped: () => void;
  /** Takes the words instead of a toast, where a drawer would cover that. */
  onNote?: (text: string) => void;
  onClose: () => void;
}

export function StopContacting({ people, onStopped, onNote, onClose }: StopContactingProps) {
  const client = useQueryClient();
  const refresh = () => client.invalidateQueries({ queryKey: CONTACTS_KEY });
  const [first] = people;
  const who = people.length === 1 ? describe(first) : contacts.people(people.length);
  return (
    <ConfirmDialog
      title={contacts.suppressTitle(who)}
      text={contacts.suppressText}
      confirm={contacts.suppress}
      isDestructive
      // One after another. Stopping someone twice changes nothing, so trying again is safe.
      send={async () => {
        for (const { id } of people) {
          await api("post", "/api/v1/contacts/{contact_id}/suppress", { path: { contact_id: id } });
        }
      }}
      onSuccess={() => {
        void refresh();
        onStopped();
        const text = contacts.suppressedNow(who);
        if (onNote) onNote(text);
        else toast(text, first.id);
      }}
      onError={refresh}
      onClose={onClose}
    >
      {people.length > 1 && (
        <ul className="lines">
          {people.map((person) => (
            <li key={person.id}>{describe(person)}</li>
          ))}
        </ul>
      )}
    </ConfirmDialog>
  );
}
