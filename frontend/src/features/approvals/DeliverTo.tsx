import type { Schemas } from "../../api/client.ts";
import { TextField } from "../../components/Field.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { CardPart } from "../../components/Section.tsx";
import type { Json } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { VoiceStrip } from "../evidence/VoiceStrip.tsx";
import { addressOf, saidAddress } from "./lines.ts";
import { originalPayloadOf, payloadOf } from "./payload.ts";
import { STEP_FORM } from "./StepForm.tsx";

const { address: words } = strings.approvals;
/** The only action that sends goods anywhere. */
const SENDS_GOODS = "create_order";
/** What the server accepts too. */
const LONGEST = 500;

interface DeliverToProps {
  proposal: Schemas["ProposalDetail"];
  /** What is typed so far, while a person edits the request. */
  draft?: string;
  onChange?: (address: string) => void;
}

/** Where the goods should go, with the words behind it. Quiet when nobody said a word about it. */
export function DeliverTo({ proposal, draft, onChange }: DeliverToProps) {
  if (proposal.action !== SENDS_GOODS) return null;
  const said = saidAddress(proposal);
  const address = addressOf(payloadOf(proposal));
  if (!said && !address && !onChange) return null;
  const isByPerson = address !== "" && address !== addressOf(originalPayloadOf(proposal));
  return (
    <CardPart title={words.title}>
      {onChange ? (
        <TextField
          form={STEP_FORM}
          label={words.label}
          hint={words.hint}
          maxLength={LONGEST}
          autoComplete="off"
          value={draft ?? ""}
          onChange={onChange}
        />
      ) : (
        <p>
          {address ? (
            <strong>
              <PlainText text={address} />
            </strong>
          ) : (
            words[said?.status === "refused" ? "refused" : "unclear"]
          )}
          {isByPerson && <span className="muted small block">{words.byPerson}</span>}
        </p>
      )}
      {said && said.quotes.length > 0 && (
        <VoiceStrip
          valueId={said.id}
          name={words.title}
          callId={proposal.call_id}
          quotes={said.quotes}
          value={said.value as Json}
        />
      )}
    </CardPart>
  );
}
