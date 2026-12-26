/** How loud each part of a sound is, from 0 to 1. The loudest part is 1. Silence stays 0. */
export function peaksOf(channels: readonly Float32Array[], count: number): number[] {
  const length = Math.max(0, ...channels.map((samples) => samples.length));
  const peaks = Array.from({ length: count }, (_, index) => {
    const from = Math.floor((index * length) / count);
    const to = Math.max(from + 1, Math.floor(((index + 1) * length) / count));
    let peak = 0;
    for (const samples of channels) {
      for (let at = from; at < to; at++) peak = Math.max(peak, Math.abs(samples[at] ?? 0));
    }
    return peak;
  });
  const loudest = Math.max(0, ...peaks);
  // Below this is the noise of a quiet line. Drawing it large would look like speech.
  return loudest < 0.01 ? peaks.map(() => 0) : peaks.map((peak) => peak / loudest);
}
