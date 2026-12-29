import type { Schemas } from "../../api/client.ts";
import { Facts } from "../../components/Facts.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { Tag } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";

const text = strings.accuracy;

/** One set of 20 questions: how many were right, and every wrong reply in full. */
export function Round({ round }: { round: Schemas["ConsultantRound"] }) {
  const { number, measured, reason } = round;
  return (
    <div className="grid gap-3">
      <div>
        <h3>
          {text.assistant.round(number)}
          {measured && `: ${text.assistant.right(measured.right, measured.total)}`}
        </h3>
        {measured ? (
          <p className="text-sm wrap-anywhere text-muted-foreground">
            {text.assistant.asked(measured.asked_on, measured.model)}
          </p>
        ) : (
          <p>
            <Tag text={text.notMeasured} />{" "}
            {reason && (
              <span className="text-sm text-muted-foreground">{text.results.reason(reason)}</span>
            )}
          </p>
        )}
      </div>
      {measured && <WrongReplies replies={measured.errors} />}
    </div>
  );
}

function WrongReplies({ replies }: { replies: readonly Schemas["WrongReply"][] }) {
  if (replies.length === 0) return <p>{text.assistant.none}</p>;
  return (
    <>
      <p className="font-medium">{text.assistant.mistakes(replies.length)}</p>
      <ul className="grid gap-3">
        {replies.map(({ id, question, wanted, reply }) => (
          <li key={id} className="grid gap-2 rounded-lg border p-4 wrap-anywhere">
            <p className="font-semibold">
              <PlainText text={question} />
            </p>
            <Facts
              facts={{
                [text.assistant.wanted]: <PlainText text={wanted} />,
                [text.assistant.reply]: (
                  <span className="whitespace-pre-line">
                    <PlainText text={reply ?? text.assistant.noReply} />
                  </span>
                ),
              }}
            />
          </li>
        ))}
      </ul>
    </>
  );
}
