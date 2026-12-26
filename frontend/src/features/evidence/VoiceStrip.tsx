import { useEffect, useEffectEvent, useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { useKeys } from "../../app/useKeys.ts";
import { Link } from "../../app/router.tsx";
import { useWidth } from "../../components/charts/useWidth.ts";
import { Icon } from "../../components/Icon.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { SpokenValue } from "../../components/SpokenValue.tsx";
import { findSpoken } from "../../components/spoken.ts";
import { formatPosition } from "../../format.ts";
import type { Json } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { CallLine } from "./CallLine.tsx";
import { linkTo } from "./links.ts";
import { useClip } from "./useClip.ts";
import { usePeaks } from "./usePeaks.ts";
import { Wave } from "./Wave.tsx";

const { evidence } = strings;
/** What the times beside the wave need. */
const TIME_WIDTH = 118;

interface VoiceStripProps {
  valueId: string;
  /** What the clip proves, for people who hear the button and not its surroundings. */
  name: string;
  callId: string;
  quotes: readonly Schemas["Quote"][];
  /** Underlined where it stands in the words. */
  value?: Json;
  unit?: string | null;
}

/** Beside others in a list. Its sound is loaded only when somebody plays it. */
export function VoiceStrip(props: VoiceStripProps) {
  const [wasPlayed, setWasPlayed] = useState(false);
  const clip = useClip(props.valueId);
  return (
    <Strip
      {...props}
      clip={{
        ...clip,
        toggle: () => {
          setWasPlayed(true);
          clip.toggle();
        },
      }}
      loadsWave={wasPlayed}
    />
  );
}

interface MainVoiceStripProps extends VoiceStripProps {
  /** The whole call, once it is known. */
  lines: readonly Schemas["TranscriptLine"][] | undefined;
  /** Plays at once when this is above 0, and again each time it grows. */
  plays: number;
}

/** The one that a screen is about: the space bar plays it, and it shows its place in the call. */
export function MainVoiceStrip({ lines, plays, ...props }: MainVoiceStripProps) {
  const clip = useClip(props.valueId);
  useKeys({ " ": clip.toggle });
  const play = useEffectEvent(clip.toggle);
  useEffect(() => {
    if (plays > 0) play();
  }, [plays]);
  return <Strip {...props} clip={clip} loadsWave lines={lines ?? []} />;
}

interface StripProps extends VoiceStripProps {
  clip: ReturnType<typeof useClip>;
  loadsWave: boolean;
  /** Left out where the place in the call is not shown. */
  lines?: readonly Schemas["TranscriptLine"][];
}

/** The one dark surface of the product. It always means that a person said this. */
function Strip({ valueId, name, callId, quotes, value, unit, clip, loadsWave, lines }: StripProps) {
  const peaks = usePeaks(valueId, loadsWave);
  const { ref, width } = useWidth<HTMLDivElement>();
  const { label, isPlaying, isBusy, error, toggle, position, length, sound } = clip;
  const heard = length ? position / length : 0;
  // A corrected value stands in more than one quote. The last one is what counts.
  const marked = quotes.findLast(({ text }) => findSpoken(text, value ?? null, unit));
  return (
    <>
      <div className="strip">
        <button
          type="button"
          className="play"
          aria-label={`${label}: ${name}`}
          aria-disabled={isBusy || undefined}
          onClick={() => {
            if (!isBusy) toggle();
          }}
        >
          <Icon name={isPlaying ? "stop" : "play"} />
        </button>
        <div ref={ref} className="strip-main">
          {quotes.map((quote, index) => (
            <blockquote
              key={quote.utterance_id}
              className={index < quotes.length - 1 ? "earlier" : undefined}
            >
              {quote.speaker === "agent" && <span>{strings.calls.speakers.agent}</span>}
              <p>
                <SpokenValue
                  text={quote.text}
                  value={quote === marked ? (value ?? null) : null}
                  unit={unit ?? null}
                />
              </p>
            </blockquote>
          ))}
          <div className="strip-wave">
            <Wave peaks={peaks} width={width - TIME_WIDTH} heard={isPlaying ? heard : 0} />
            <Times {...{ callId, quotes, isPlaying, position, length }} />
          </div>
          {lines && <CallLine lines={lines} quotes={lines.length ? quotes : []} width={width} />}
        </div>
      </div>
      <audio {...sound} />
      <ErrorNotice error={error} />
    </>
  );
}

interface TimesProps {
  callId: string;
  quotes: readonly Schemas["Quote"][];
  isPlaying: boolean;
  position: number;
  length: number | null;
}

function Times({ callId, quotes, isPlaying, position, length }: TimesProps) {
  const first = quotes[0];
  const last = quotes.at(-1);
  if (isPlaying && length !== null) {
    return (
      <span className="strip-time">
        <b>{formatPosition(position)}</b> / {formatPosition(length)}
      </span>
    );
  }
  if (!first || !last) return null;
  return (
    <Link className="strip-time" href={linkTo(callId, last)} title={evidence.hearLine}>
      {evidence.saidAt(formatPosition(first.start_ms), formatPosition(last.end_ms))}
    </Link>
  );
}
