import { useEffect } from "react";
import { navigate } from "../../app/router.tsx";
import { addressOfDay } from "./oldToday.ts";

/** The page about one day is part of the dashboard now. Its links go on working. */
export function TodayRedirect() {
  useEffect(() => navigate(addressOfDay(location.search), { replace: true }), []);
  return null;
}
