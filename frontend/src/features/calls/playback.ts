/** Sound that comes late is only heard as a gap when nothing is kept in hand. In seconds. */
const FIRST_LEAD = 0.2;
const MORE_LEAD = 0.1;
const LONGEST_LEAD = 0.6;
/** A silence this short was no pause of the speaker: the next sound came too late. */
const TOO_LATE = 0.5;
const LONGEST_GOODBYE = 10;

/**
 * When each piece of the agent's voice plays. Pieces follow each other without a gap. After a
 * silence the next one waits a moment, so that a slow connection can catch up, and it waits longer
 * once that was not enough.
 */
export class Timeline {
  #lead = FIRST_LEAD;
  #end = -Infinity;

  /** Where on the audio clock a piece of this length starts. */
  place(now: number, length: number): number {
    if (this.#end <= now) {
      if (now - this.#end < TOO_LATE) this.#lead = Math.min(this.#lead + MORE_LEAD, LONGEST_LEAD);
      this.#end = now + this.#lead;
    }
    const start = this.#end;
    this.#end += length;
    return start;
  }

  /** How long what is placed still plays. */
  left(now: number): number {
    return Math.max(this.#end - now, 0);
  }

  /** The agent was interrupted. What comes next is a new sentence, not a late one. */
  clear(): void {
    this.#end = -Infinity;
  }
}

/** 16-bit sound, low byte first. A WAV header before it would be heard as a click. */
export function samplesOf(sound: Uint8Array): Float32Array<ArrayBuffer> {
  const start = headerLength(sound);
  const view = new DataView(sound.buffer, sound.byteOffset + start, sound.byteLength - start);
  const samples = new Float32Array(Math.floor(view.byteLength / 2));
  for (let index = 0; index < samples.length; index += 1) {
    samples[index] = view.getInt16(index * 2, true) / 32_768;
  }
  return samples;
}

function headerLength(sound: Uint8Array): number {
  const word = (at: number) => String.fromCharCode(...sound.subarray(at, at + 4));
  if (word(0) !== "RIFF") return 0;
  const view = new DataView(sound.buffer, sound.byteOffset, sound.byteLength);
  for (let at = 12; at + 8 <= sound.byteLength;) {
    if (word(at) === "data") return at + 8;
    const size = view.getUint32(at + 4, true);
    at += 8 + size + (size % 2);
  }
  return sound.byteLength;
}

/** Plays the agent's voice in place of the SDK, which keeps nothing in hand and so stutters. */
export class Speaker {
  readonly #timeline = new Timeline();
  readonly #playing = new Set<AudioBufferSourceNode>();
  #context: AudioContext | null = null;

  async play(sound: Uint8Array, sampleRate: number): Promise<void> {
    const samples = samplesOf(sound);
    if (samples.length === 0) return;
    // At the voice's own rate, so the browser converts one stream and not each piece alone.
    const context = (this.#context ??= new AudioContext({ sampleRate }));
    if (context.state === "suspended") await context.resume();
    // The call ended meanwhile.
    if (context !== this.#context) return;
    const buffer = context.createBuffer(1, samples.length, sampleRate);
    buffer.copyToChannel(samples, 0);
    const source = context.createBufferSource();
    source.buffer = buffer;
    source.connect(context.destination);
    source.onended = () => this.#playing.delete(source);
    this.#playing.add(source);
    source.start(this.#timeline.place(context.currentTime, buffer.duration));
  }

  interrupt(): void {
    for (const source of this.#playing) source.stop();
    this.#playing.clear();
    this.#timeline.clear();
  }

  /** Resolves once the agent's last words were heard. */
  finished(): Promise<void> {
    const left = this.#context ? this.#timeline.left(this.#context.currentTime) : 0;
    const wait = Math.min(left, LONGEST_GOODBYE) * 1000;
    return new Promise((resolve) => setTimeout(resolve, wait));
  }

  async close(): Promise<void> {
    this.interrupt();
    const context = this.#context;
    this.#context = null;
    await context?.close();
  }
}
