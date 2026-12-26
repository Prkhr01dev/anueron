import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { useClip } from "./useClip.ts";

interface ClipButtonProps {
  valueId: string;
  /** What the clip proves, for people who hear the button and not its surroundings. */
  name: string;
}

/** Only the button, where the words are already on the page. */
export function ClipButton({ valueId, name }: ClipButtonProps) {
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
