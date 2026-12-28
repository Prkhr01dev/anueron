import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { Dialog } from "../../components/Dialog.tsx";
import { TextField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { JsonView } from "../../components/JsonView.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Tag, type Tone } from "../../components/Tag.tsx";
import { refuse, toast } from "../../components/toast.ts";
import { humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import {
  decideEach,
  reasonToLeaveOut,
  summaryOfAll,
  totalsOf,
  type Decision,
  type Outcome,
} from "./bulk.ts";
import { StockChange } from "./Ledger.tsx";
import { payloadOf } from "./payload.ts";
import { LIST_ID, requestsQuery } from "./queries.ts";
import { summaryOf } from "./summary.ts";

const { approvals, common } = strings;
const { bulk } = approvals;

type Proposal = Schemas["ProposalDetail"];

const TONES: Record<Outcome["state"], Tone> = {
  sending: "info",
  done: "good",
  refused: "danger",
  unknown: "danger",
  not_sent: "neutral",
};

interface BulkDecisionProps {
  decision: Decision;
  ids: readonly string[];
  /** Before anything was sent. */
  onCancel: () => void;
  /** Afterwards, whatever came of it. */
  onDone: () => void;
}

/** Reads every request first, so that people see exactly what they decide about. */
export function BulkDecision({ decision, ids, onCancel, onDone }: BulkDecisionProps) {
  const [isBusy, setIsBusy] = useState(false);
  const [hasSent, setHasSent] = useState(false);
  const onClose = hasSent ? onDone : onCancel;
  const query = useQuery({
    ...requestsQuery(ids),
    queryKey: ["bulk-decision", ...ids],
    // What is on the screen is what gets sent, so it never changes underneath.
    staleTime: "static",
    gcTime: 0,
  });
  return (
    <Dialog title={bulk.titles[decision]} onClose={onClose} isBusy={isBusy}>
      <QueryView query={query}>
        {(proposals) => (
          <Requests
            decision={decision}
            proposals={proposals}
            isBusy={isBusy}
            onSending={(isSending) => {
              setIsBusy(isSending);
              setHasSent(true);
            }}
            onClose={onClose}
            onDone={onDone}
          />
        )}
      </QueryView>
    </Dialog>
  );
}

interface RequestsProps {
  decision: Decision;
  proposals: Proposal[];
  isBusy: boolean;
  onSending: (isSending: boolean) => void;
  onClose: () => void;
  onDone: () => void;
}

function Requests({ decision, proposals, isBusy, onSending, onClose, onDone }: RequestsProps) {
  const { role } = useUser();
  const client = useQueryClient();
  const [reason, setReason] = useState("");
  const [outcomes, setOutcomes] = useState<ReadonlyMap<string, Outcome>>(new Map());
  const leaving = useRef<AbortController | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    leaving.current = controller;
    return () => controller.abort();
  }, []);

  const checked = proposals.map((proposal) => ({
    proposal,
    leftOut: reasonToLeaveOut(proposal, decision, role),
  }));
  const included = checked.filter(({ leftOut }) => !leftOut).map(({ proposal }) => proposal);
  const leftOut = checked.filter(({ leftOut }) => leftOut);
  const hasStarted = outcomes.size > 0;

  async function decide(): Promise<void> {
    const signal = leaving.current?.signal;
    if (!signal || hasStarted) return;
    const found = new Map<string, Outcome>();
    onSending(true);
    await decideEach(
      included,
      (proposal) => send(decision, proposal, reason),
      (id, outcome) => {
        found.set(id, outcome);
        setOutcomes(new Map(found));
      },
      signal,
    );
    onSending(false);
    void client.invalidateQueries();
    if ([...found.values()].every(({ state }) => state === "done")) {
      toast(bulk.done[decision](found.size));
      onDone();
    } else if (signal.aborted) {
      refuse(summaryOfAll(decision, found.values()), {
        href: "/approvals",
        label: strings.errors.toList(approvals.title),
        focusId: LIST_ID,
      });
    }
  }

  return (
    <Form error={null} onSubmit={() => void decide()}>
      {included.length > 0 && <p>{hasStarted ? bulk.results : bulk.checks[decision]}</p>}
      <ul className="items">
        {included.map((proposal) => (
          <li key={proposal.id} className="item">
            <Request proposal={proposal} note={outcomes.get(proposal.id)?.message} />
            <State outcome={outcomes.get(proposal.id)} />
          </li>
        ))}
      </ul>
      {decision === "approved" && !hasStarted && <StockAfter proposals={included} />}
      {leftOut.length > 0 && (
        <section className="card-part">
          <h3>{bulk.staysWaiting}</h3>
          <ul className="items">
            {leftOut.map(({ proposal, leftOut }) => (
              <li key={proposal.id} className="item">
                <Request proposal={proposal} note={leftOut ?? undefined} />
              </li>
            ))}
          </ul>
        </section>
      )}
      {decision === "declined" && included.length > 0 && !hasStarted && (
        <TextField
          label={approvals.reason}
          hint={bulk.reasonHint}
          maxLength={500}
          required
          value={reason}
          onChange={setReason}
        />
      )}
      <div className="actions">
        <Button isBusy={isBusy} onClick={onClose}>
          {hasStarted ? common.close : common.cancel}
        </Button>
        {included.length > 0 && !(hasStarted && !isBusy) && (
          <Button type="submit" look="dark" isBusy={isBusy}>
            {bulk.confirm[decision](included.length)}
          </Button>
        )}
      </div>
    </Form>
  );
}

function send(decision: Decision, { id, version }: Proposal, reason: string): Promise<Proposal> {
  const path = { proposal_id: id };
  return decision === "approved"
    ? api("post", "/api/v1/proposals/{proposal_id}/approve", { path, body: { version } })
    : api("post", "/api/v1/proposals/{proposal_id}/decline", { path, body: { version, reason } });
}

/** After all of them together: each alone may fit when all of them do not. */
function StockAfter({ proposals }: { proposals: readonly Proposal[] }) {
  const totals = totalsOf(proposals);
  if (totals.length === 0) return null;
  return (
    <section className="card-part">
      <h3>{bulk.stockAfter}</h3>
      <ul className="stock-after">
        {totals.map(({ label, unit, before, after }) => (
          <li key={`${label} ${unit}`}>
            <span>{label}</span>
            <StockChange before={before} after={after} />
          </li>
        ))}
      </ul>
    </section>
  );
}

interface RequestProps {
  proposal: Proposal;
  note?: string | undefined;
}

function Request({ proposal, note }: RequestProps) {
  return (
    <div className="item-main">
      <strong>{proposal.contact_name}</strong>
      <span className="muted small">
        {humanise(proposal.action)}, {approvals.versionShown(proposal.version).toLowerCase()}
      </span>
      {proposal.summary === null ? <JsonView value={payloadOf(proposal)} /> : summaryOf(proposal)}
      {note && <span className="problem small">{note}</span>}
    </div>
  );
}

function State({ outcome }: { outcome: Outcome | undefined }) {
  if (!outcome) return null;
  return (
    <span role="status">
      <Tag tone={TONES[outcome.state]} text={bulk.states[outcome.state]} />
    </span>
  );
}
