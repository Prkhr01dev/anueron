import { useEffect, useRef } from "react";
import type { Schemas } from "../../api/client.ts";
import { announce } from "../../app/announce.ts";
import { href } from "../../app/match.ts";
import { cameFromLink, Link } from "../../app/router.tsx";
import { useIsPhone } from "../../app/useIsPhone.ts";
import { Icon } from "../../components/Icon.tsx";
import { formatDayTime, formatPosition } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { timeOf } from "./days.ts";
import { ProposalStatusTag } from "./ProposalStatusTag.tsx";

const { approvals } = strings;

interface CaseHeadProps {
  proposal: Schemas["ProposalDetail"];
  call: Schemas["CallDetail"] | undefined;
  listHref: string;
}

export function CaseHead({ proposal, call, listHref }: CaseHeadProps) {
  const { call_id: id, playbook, status } = proposal;
  const length = call?.recording_ms;
  return (
    <div className="eyebrow">
      <Link className="back phone-only" href={listHref}>
        <Icon name="left" />
        {approvals.allRequests}
      </Link>
      <ProposalStatusTag status={status} />
      <span>{playbook}</span>
      <span>{formatDayTime(timeOf(proposal))}</span>
      <Link className="text-link" href={href("/calls/:id", { id })}>
        {length ? approvals.call(formatPosition(length)) : approvals.openCall}
      </Link>
    </div>
  );
}

/** A phone shows only the request, so it takes the focus. Beside the list it is read out. */
export function useHeading(name: string) {
  const heading = useRef<HTMLHeadingElement>(null);
  const isPhone = useIsPhone();
  const atOpening = useRef({ name, isPhone });
  useEffect(() => {
    if (!cameFromLink()) return;
    if (atOpening.current.isPhone) {
      window.scrollTo(0, 0);
      heading.current?.focus({ preventScroll: true });
    } else {
      announce(heading.current?.textContent ?? atOpening.current.name);
    }
  }, []);
  return heading;
}
