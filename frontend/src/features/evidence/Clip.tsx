import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { Player } from "../../components/Player.tsx";
import { formatPosition } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { useClip } from "./useClip.ts";

/** Opens the call at the line in which this was said. */
export function linkTo(callId: string, { utterance_id }: Schemas["Quote"]): string {
  return `${href("/calls/:id", { id: callId })}?line=${utterance_id}`;
}

interface ClipProps {
  valueId: string;
  /** What the clip proves, for people who hear the button and not its surroundings. */
  name: string;
}

/** The words behind a value, and the seconds of the call in which they were said. */
export function ClipPlayer({
  valueId,
  name,
  callId,
  quotes,
}: ClipProps & { callId: string; quotes: Schemas["Quote"][] }) {
  const { label, isPlaying, isBusy, error, toggle, position, length, sound } = useClip(valueId);
  return (
    <>
      <Player
        label={`${label}: ${name}`}
        isPlaying={isPlaying}
        isBusy={isBusy}
        onToggle={toggle}
        position={position}
        length={length}
      >
        {quotes.map((quote) => (
          <Words key={quote.utterance_id} callId={callId} quote={quote} />
        ))}
      </Player>
      <audio {...sound} />
      <ErrorNotice error={error} />
    </>
  );
}

function Words({ callId, quote }: { callId: string; quote: Schemas["Quote"] }) {
  const { speaker, text, start_ms, end_ms } = quote;
  return (
    <blockquote>
      <p className="words">{text}</p>
      <p className="muted small">
        {strings.calls.speakers[speaker]},{" "}
        {strings.evidence.saidAt(formatPosition(start_ms), formatPosition(end_ms))}.{" "}
        <Link className="text-link" href={linkTo(callId, quote)}>
          {strings.evidence.hearLine}
        </Link>
      </p>
    </blockquote>
  );
}

/** Only the round button, where the words are already on the page. */
export function ClipButton({ valueId, name }: ClipProps) {
  const { label, isPlaying, isBusy, error, toggle, sound } = useClip(valueId);
  return (
    <>
      <Button isIcon aria-label={`${label}: ${name}`} isBusy={isBusy} onClick={toggle}>
        <Icon name={isPlaying ? "stop" : "play"} />
      </Button>
      <audio {...sound} />
      <ErrorNotice error={error} />
    </>
  );
}
