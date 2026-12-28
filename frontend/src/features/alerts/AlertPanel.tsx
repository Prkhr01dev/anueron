import type { ComponentProps } from "react";
import type { Schemas } from "../../api/client.ts";
import { moveFocus } from "../../app/announce.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { Drawer } from "../../components/Drawer.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { formatDayTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { mayDecide } from "../approvals/bulk.ts";
import { REQUEST_ID } from "../approvals/queries.ts";
import type { useDeviceAlerts } from "./deviceAlerts.ts";
import { countNew, unseenOf, type Seen } from "./seen.ts";
import { needsChecking, whatOf } from "./words.ts";

const { alerts, approvals } = strings;
type Request = Schemas["ProposalSummary"];
type Device = ReturnType<typeof useDeviceAlerts>;

interface AlertPanelProps {
  query: ComponentProps<typeof QueryView<Schemas["Page_ProposalSummary_"]>>["query"];
  /** What the person had seen before it opened. */
  seen: Seen;
  device: Device;
  onClose: () => void;
}

export function AlertPanel({ query, seen, device, onClose }: AlertPanelProps) {
  const count = query.data ? countNew(query.data, seen) : "";
  const title = (
    <>
      {alerts.title} {count && <span className="alert-count">{alerts.countNew(count)}</span>}
    </>
  );
  return (
    <Drawer title={title} onClose={onClose}>
      <div className="stack">
        <QueryView query={query}>
          {({ items }) =>
            items.length === 0 ? (
              <EmptyState icon="bell" text={alerts.empty} />
            ) : (
              <div
                onClick={({ defaultPrevented }) => {
                  // Only a link that was followed here prevents what the browser would do.
                  if (!defaultPrevented) return;
                  onClose();
                  moveFocus(REQUEST_ID);
                }}
              >
                <ul className="alert-list">
                  {items.map((request) => (
                    <Row
                      key={request.id}
                      request={request}
                      isNew={unseenOf([request], seen).length > 0}
                    />
                  ))}
                </ul>
                <Link className="text-link" href="/approvals">
                  {alerts.openAll}
                </Link>
              </div>
            )
          }
        </QueryView>
        <DeviceAlerts {...device} />
      </div>
    </Drawer>
  );
}

function Row({ request, isNew }: { request: Request; isNew: boolean }) {
  const { role } = useUser();
  return (
    <li>
      <Link href={href("/approvals/:id", { id: request.id })}>
        <span className="alert-what">
          {isNew && <span className="new">{alerts.isNew}</span>}{" "}
          <strong>
            <PlainText text={request.contact_name} />
          </strong>
          <PlainText text={whatOf(request)} />
        </span>
        <span className="muted small">
          {formatDayTime(request.created_at)}
          {needsChecking(request) && ` · ${alerts.needsChecking}`}
        </span>
        {!mayDecide(role, request) && <span className="muted small">{approvals.ownerOnly}</span>}
      </Link>
    </li>
  );
}

function DeviceAlerts({ state, turnOn, turnOff }: Device) {
  const { device } = alerts;
  return (
    <section className="device-alerts">
      <div>
        <h3>{device.title}</h3>
        <p className="muted small" role="status">
          {device[state]}
        </p>
      </div>
      {state === "off" && <Button onClick={() => void turnOn()}>{device.turnOn}</Button>}
      {state === "on" && <Button onClick={turnOff}>{device.turnOff}</Button>}
    </section>
  );
}
