import type { Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";

type Order = Schemas["OrderDetail"];
export type HowItLeft = Schemas["HowItLeft"];

/** What is typed in the dialog. What does not fit the chosen way is kept, but not sent. */
export interface Leaving {
  way: Schemas["DispatchWay"];
  vehicle: string;
  vehicle_number: string;
  driver: string;
  supervisor: string;
}

/** Starts with what was saved last, also after the order was taken back. */
export function leavingFrom(saved: HowItLeft | null): Leaving {
  return {
    way: saved?.way ?? "vehicle",
    vehicle: saved?.vehicle ?? "",
    vehicle_number: saved?.vehicle_number ?? "",
    driver: saved?.driver ?? "",
    supervisor: saved?.supervisor ?? "",
  };
}

/** Only what is on the screen for the chosen way. */
export function howItLeft({ way, supervisor, ...byVehicle }: Leaving): HowItLeft {
  return way === "vehicle" ? { way, supervisor, ...byVehicle } : { way, supervisor };
}

/** Whether the server has what was sent. It trims every text and writes the number in capitals. */
export function isSaved(saved: HowItLeft | null, sent: HowItLeft): boolean {
  if (!saved) return false;
  const number = (how: HowItLeft) => how.vehicle_number?.trim().toUpperCase();
  return (
    saved.way === sent.way &&
    number(saved) === number(sent) &&
    (["vehicle", "driver", "supervisor"] as const).every(
      (name) => (saved[name] ?? undefined) === sent[name]?.trim(),
    )
  );
}

/** The numbers of the typed vehicle if it is a known one, otherwise all. */
export function numbersFor(
  vehicle: string,
  known: readonly Schemas["EarlierVehicle"][],
): readonly Schemas["EarlierVehicle"][] {
  const same = known.filter((each) => each.vehicle === vehicle.trim());
  return same.length > 0 ? same : known;
}

/** What an order that has left still lacks. Before that, a missing bill is not news. */
export function missingIn({
  stage,
  dispatch,
  bills,
}: Pick<Order, "stage" | "dispatch" | "bills">): string | null {
  if (stage !== "handed_over") return null;
  const { left, bill, both } = strings.orders.missing;
  if (!dispatch) return bills.length === 0 ? both : left;
  return bills.length === 0 ? bill : null;
}
