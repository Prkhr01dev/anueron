import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useEffectEvent, useRef, useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { href, match } from "../../app/match.ts";
import { usePath } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { notify } from "../../components/toast.ts";
import { remember, remembered } from "../../remembered.ts";
import { strings } from "../../strings/index.ts";
import { newestOpenQuery, refreshLists, REQUEST_ID } from "../approvals/queries.ts";
import { AlertPanel } from "./AlertPanel.tsx";
import { showDeviceAlert, useDeviceAlerts } from "./deviceAlerts.ts";
import { arrivedSince, newestOf, readSeen, seeAll, seeOne, unseenOf, type Seen } from "./seen.ts";
import { arrivalText } from "./words.ts";

const { alerts } = strings;
type Request = Schemas["ProposalSummary"];

/** Tells owners and managers what callers ask for, on every screen. It decides nothing (FR-9). */
export function AlertBell({ userId }: { userId: string }) {
  const client = useQueryClient();
  const device = useDeviceAlerts(userId);
  const query = useQuery(newestOpenQuery(device.state === "on"));
  const { data } = query;
  const [seen, see] = useSeen(userId);
  /** What had been seen when the panel opened, so that it can mark the rest as new. */
  const [seenBefore, setSeenBefore] = useState<Seen | null>(null);
  const isOpen = seenBefore !== null;

  const openedId = match("/approvals/:id", usePath())?.id;
  const markOpened = useEffectEvent((id: string) => see((current) => seeOne(id, current)));
  useEffect(() => {
    if (openedId) markOpened(openedId);
  }, [openedId]);

  const tell = useEffectEvent((arrived: readonly Request[], isMore: boolean) => {
    refreshLists(client);
    if (isOpen) return; // They are in the list that the person is looking at.
    // Read again: another tab may have shown them already.
    const unseen = unseenOf(arrived, readSeen(remembered(nameFor(userId))));
    const [newest] = unseen;
    if (!newest) return;
    const isOne = unseen.length === 1;
    const target = isOne ? href("/approvals/:id", { id: newest.id }) : "/approvals";
    if (document.hidden && device.state === "on") {
      showDeviceAlert(isOne ? alerts.notice.one : alerts.notice.many, newest.id, target);
      return;
    }
    const label = isOne ? alerts.one : alerts.many;
    notify(arrivalText(unseen, isMore), { href: target, label, focusId: REQUEST_ID });
  });
  const known = useRef<string | null>(null);
  useEffect(() => {
    if (!data) return;
    const arrived = arrivedSince(data.items, known.current);
    known.current = newestOf(data.items, known.current ?? "");
    const isMore = arrived.length === data.items.length && data.next_before !== null;
    if (arrived.length > 0) tell(arrived, isMore);
  }, [data]);

  const rows = data?.items ?? [];
  const seeShown = () => see((current) => seeAll(rows, current));
  const unseen = isOpen ? 0 : unseenOf(rows, seen).length;
  const isMore = unseen === rows.length && Boolean(data?.next_before);
  const count = unseen === 0 ? "" : `${unseen}${isMore ? "+" : ""}`;
  return (
    <div className="bell">
      <Button
        look="bare"
        isIcon
        aria-label={alerts.bell(count)}
        aria-haspopup="dialog"
        title={alerts.title}
        onClick={() => {
          setSeenBefore(seen);
          seeShown();
        }}
      >
        <Icon name="bell" />
        {count && <span className="bell-count">{count}</span>}
      </Button>
      {seenBefore && (
        <AlertPanel
          query={query}
          seen={seenBefore}
          device={device}
          onClose={() => {
            // With what came while it was open.
            seeShown();
            setSeenBefore(null);
          }}
        />
      )}
    </div>
  );
}

/** An account belongs to one business, so its ID also keeps two businesses apart. */
function nameFor(userId: string): string {
  return `seen_requests.${userId}`;
}

function useSeen(userId: string) {
  const name = nameFor(userId);
  const [seen, setSeen] = useState(() => readSeen(remembered(name)));
  function see(change: (current: Seen) => Seen): void {
    const current = readSeen(remembered(name));
    const next = change(current);
    if (next !== current) remember(name, JSON.stringify(next));
    setSeen(next);
  }
  return [seen, see] as const;
}
