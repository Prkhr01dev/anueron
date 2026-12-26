import { navigate } from "../../app/router.tsx";
import type { Person } from "./audience.ts";

let handedOver: readonly Person[] = [];

/** Opens Call people with these chosen. Not in the address, which would show who they are. */
export function callPeople(people: readonly Person[]): void {
  handedOver = people;
  navigate("/runs/new");
}

export function peopleHandedOver(): readonly Person[] {
  return handedOver;
}

/** Once the page has them. Opening it again later starts with nobody. */
export function clearHandOver(): void {
  handedOver = [];
}
