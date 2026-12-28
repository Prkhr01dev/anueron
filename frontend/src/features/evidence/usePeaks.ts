import { useQuery } from "@tanstack/react-query";
import { peaksOf } from "./wave.ts";

/** More than any screen has room for. A narrow strip draws fewer. */
const DETAIL = 400;
/** Enough to see where somebody speaks, and quick to go through. */
const RATE = 8000;

/** How loud the clip at this address is over its length, read from its own sound. Undefined until that is known. */
export function usePeaks(src: string, isWanted: boolean): Float32Array | undefined {
  return useQuery({
    queryKey: ["clip-peaks", src],
    queryFn: async ({ signal }) => {
      const response = await fetch(src, { signal });
      // Only the drawing is missing then. The play button says what is wrong.
      if (!response.ok) throw new Error(`The clip answered ${String(response.status)}`);
      const sound = await new OfflineAudioContext(1, 1, RATE).decodeAudioData(
        await response.arrayBuffer(),
      );
      const channels = Array.from({ length: sound.numberOfChannels }, (_, channel) =>
        sound.getChannelData(channel),
      );
      return Float32Array.from(peaksOf(channels, DETAIL));
    },
    enabled: isWanted,
    // A recording never changes, so a refresh after a decision must not load it again.
    staleTime: "static",
    retry: false,
  }).data;
}
