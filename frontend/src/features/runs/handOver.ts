import type { Schemas } from "../../api/client.ts";
import { onForget } from "../../api/queryClient.ts";
import { navigate } from "../../app/router.tsx";
import type { Person } from "./audience.ts";

/** What the calls should say, in each language a playbook can open in. */
export type SpokenMessage = Record<Schemas["Language"], string>;

interface HandOver {
  people: readonly Person[];
  message: SpokenMessage | null;
}

const NOTHING: HandOver = { people: [], message: null };
let handedOver = NOTHING;

/** Opens Call people with these chosen. Not in the address, which would show who they are. */
export function callPeople(people: readonly Person[], message: SpokenMessage | null = null): void {
  handedOver = { people, message };
  navigate("/runs/new");
}

export function peopleHandedOver(): readonly Person[] {
  return handedOver.people;
}

export function hasMessageHandedOver(): boolean {
  return handedOver.message !== null;
}

/** In the language that the playbook opens in, or empty. */
export function messageHandedOver(language: Schemas["Language"] | undefined): string {
  return language ? (handedOver.message?.[language] ?? "") : "";
}

/** Once the page has them. Opening it again later starts with nobody. */
export function clearHandOver(): void {
  handedOver = NOTHING;
}

onForget(clearHandOver);
