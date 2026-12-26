import type { Schemas } from "../../api/client.ts";

type Waiting = Pick<Schemas["WaitingRequest"], "can_call" | "contact">;

/** Each person once, however often they asked, and only those an AI may call. */
export function peopleToCall(requests: readonly Waiting[]) {
  const people = requests.flatMap(({ can_call, contact }) => (can_call && contact ? contact : []));
  return [...new Map(people.map((person) => [person.id, person])).values()];
}
