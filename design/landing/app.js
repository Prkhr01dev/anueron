import { glass } from "./glass.js";

const $ = (id) => document.getElementById(id);
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const wide = matchMedia("(min-width:960px) and (min-height:700px)"); // as in styles.css
const EASE = "cubic-bezier(.23,1,.32,1)";
const journey = $("journey");
const chapters = [...journey.querySelectorAll(".chapter")];

/* The thread: one row of bars. A shape gives each bar a height and a strength;
   the bars of the chart stand on a floor, all others grow from the middle. */
const BARS = 44;
const HOURS = [1, 2, 4, 3, 2, 1, 2, 3, 3, 2, 1]; // the day's 24 calls, 9 AM to 7 PM
const swell = (i) => 0.16 + 0.84 * Math.abs(Math.sin(i * 0.55) * Math.cos(i * 0.21));
const upTo = (count) => (i) => (i < count ? { h: 0.16, o: 1 } : { h: 0.06, o: 0.22 });
const SHAPES = {
  rest: () => ({ h: 0.05, o: 0 }),
  ring: (i) => {
    const at = (i % 22) - 5; // two rings, a pause after each
    return { h: at > 0 && at < 11 ? 0.3 + 0.6 * Math.sin((at / 11) * Math.PI) : 0.06, o: 0.9 };
  },
  voice: (i) => ({ h: swell(i), o: 1 }),
  said: (i) => ({ h: swell(i), o: 0.3 }),
  clip: (i) => ({ h: swell(i), o: i > 11 && i < 20 ? 1 : 0.22 }),
  line: () => ({ h: 0.05, o: 0 }),
  prepare: upTo(8),
  ready: upTo(24),
  calls: (i) => (i % 11 < 8 ? { h: 0.2 + 0.6 * swell(i * 1.7), o: 0.9 } : { h: 0.05, o: 0.25 }),
  day: (i) => ({ h: HOURS[Math.floor(i / 4)] / 4, o: i % 4 === 3 ? 0 : 1, floor: true }),
};
const LINE = { rest: 0.3, line: 1 }; // how strong the straight line under the bars is
const BEATING = new Set(["ring", "voice", "calls"]);

function fill(strip, count = BARS) {
  const part = (tag, name) => {
    const el = document.createElement(tag);
    el.className = name;
    strip.append(el);
    return el;
  };
  part("span", "base");
  for (let i = 0; i < count; i++) part("i", "").style.setProperty("--n", i);
  part("span", "clip");
}

function draw(strip, name, beating = BEATING.has(name) && !calm) {
  const bars = [...strip.querySelectorAll("i")];
  const stops = strip.classList.contains("beating") && !beating;
  const from = stops && bars.map((bar) => getComputedStyle(bar).scale);
  strip.classList.toggle("beating", beating);
  strip.classList.toggle("clipped", name === "clip");
  strip.querySelector(".base").style.opacity = LINE[name] ?? 0;
  bars.forEach((bar, i) => {
    const { h, o, floor } = SHAPES[name](i);
    bar.style.transform = `translateY(${floor ? (1 - h) * 50 : 0}%) scaleY(${h})`;
    bar.style.opacity = o;
    if (from) bar.animate([{ scale: from[i] }, { scale: "1 1" }], { duration: 250, easing: EASE });
  });
}

/* Voice: the visitor's own device reads the lines; without a Hindi voice they stay silent */
const canSpeak = "speechSynthesis" in window;
let sound = false; // browsers block sound until the visitor asks for it
let talking = null; // kept here because browsers can drop one that is still speaking

function hush() {
  talking = null;
  if (canSpeak) speechSynthesis.cancel();
}

function speak(line, after = () => {}) {
  const voice = canSpeak && speechSynthesis.getVoices().find((v) => v.lang.startsWith("hi") && v.localService);
  if (!sound || !voice) return;
  hush();
  const words = new SpeechSynthesisUtterance(line.querySelector("p").textContent);
  words.voice = voice;
  words.lang = voice.lang;
  words.pitch = line.classList.contains("shop") ? 0.7 : 1.1;
  const mine = { words, left: 9000 }; // the limit covers browsers that never report the end
  words.onend = words.onerror = () => {
    if (talking !== mine) return;
    talking = null;
    after();
  };
  talking = mine;
  speechSynthesis.speak(words);
}

/* A scene is a small score written in the page, in ms after it comes in: data-at appears,
   data-until leaves, data-tap is pressed, data-thread changes the bars. */
class Scene {
  constructor(el, strip) {
    this.el = el;
    this.strip = strip;
    this.cues = [];
    const add = (at, run) => this.cues.push({ at: Number(at), run });
    el.querySelectorAll("[data-at]").forEach((part) => add(part.dataset.at, (skip) => {
      part.classList.add("on");
      if (!part.matches(".talk li")) return;
      this.follow(part);
      if (!skip) speak(part);
    }));
    el.querySelectorAll("[data-until]").forEach((part) => add(part.dataset.until, () => part.classList.add("off")));
    el.querySelectorAll("[data-tap]").forEach((part) => {
      add(part.dataset.tap, (skip) => part.classList.toggle("tap", !skip));
      add(Number(part.dataset.tap) + 300, () => part.classList.remove("tap"));
    });
    el.dataset.thread.split(" ").forEach((part) => {
      const [at, shape] = part.split(":");
      add(at, (skip) => { if (!skip) draw(this.strip, shape); });
      this.last = shape;
    });
    this.cues.sort((a, b) => a.at - b.at);
    this.end = this.cues.at(-1).at + 400;
    this.rewind();
  }
  follow(line) { // keeps the newest line in view when the card is short
    const room = line.closest(".room");
    if (!room) return;
    const over = line.offsetTop + line.offsetHeight - room.clientHeight;
    line.parentElement.style.transform = over > 0 ? `translateY(${-over}px)` : "";
    room.classList.toggle("over", over > 0);
  }
  rewind() {
    this.t = 0;
    this.next = 0;
    this.done = false;
    this.el.classList.add("armed");
    this.el.querySelectorAll(".on,.off,.tap").forEach((part) => part.classList.remove("on", "off", "tap"));
    this.el.querySelector(".room")?.classList.remove("over");
    this.el.querySelector(".talk")?.style.removeProperty("transform");
  }
  finish() {
    this.cues.slice(this.next).forEach((cue) => cue.run(true));
    this.next = this.cues.length;
    this.done = true;
    draw(this.strip, this.last, false);
  }
  tick(ms) { // a line that is still being spoken holds the rest back
    this.t += ms;
    while (this.cues[this.next]?.at <= this.t && !talking) this.cues[this.next++].run(false);
    this.done = this.next === this.cues.length && this.t > this.end && !talking;
  }
}

/* The journey plays the chapter at the middle of the screen. It waits, and is silent,
   while it is paused, off screen or in a hidden tab. */
let scenes = [];
let playing = null;
let paused = false;
let away = false;
let clock = 0;
let watch = null;
let behind = null;

function label() {
  $("pause").textContent = paused ? "Play" : playing?.done ? "Play again" : "Pause";
}

function wake() {
  label();
  if (clock) return;
  let before = performance.now();
  clock = setInterval(() => {
    if (paused || away || document.hidden || !playing || playing.done) {
      clearInterval(clock);
      clock = 0;
      label();
      return;
    }
    const now = performance.now();
    const gone = Math.min(now - before, 100);
    before = now;
    if (talking && (talking.left -= gone) <= 0) talking = null;
    if (!talking) playing.tick(gone);
  }, 40);
}

/* A chapter plays once by itself. Coming back, or reaching it while paused, shows it finished. */
function enter(i) {
  const scene = scenes[i];
  if (playing === scene) return;
  hush();
  if (playing && !playing.done) {
    // Only passed by: it still gets its turn later, unless it stays on the page and would go blank
    playing.seen = !wide.matches || playing.t > 600;
    playing.finish();
  }
  journey.classList.add("begun");
  chapters.forEach((chapter, n) => {
    chapter.classList.toggle("here", n === i);
    chapter.classList.toggle("past", n < i);
    chapter.querySelector(".scene").classList.toggle("now", n === i);
  });
  playing = scene;
  if (scene.seen || paused) scene.finish();
  else replay();
  wake();
}

function replay() {
  playing.rewind();
  playing.seen = true;
}

function setUp() {
  const pinned = wide.matches;
  const shared = $("thread");
  watch?.disconnect();
  behind?.disconnect();
  hush();
  playing = null;
  journey.classList.toggle("pinned", pinned);
  document.documentElement.classList.toggle("has-pin", pinned);
  scenes = chapters.map((chapter, i) => {
    const el = chapter.querySelector(".scene");
    const strip = pinned ? shared : el.querySelector(".strip");
    if (!strip.firstChild) { fill(strip); draw(strip, "rest"); }
    const scene = new Scene(el, strip);
    scene.seen = scenes[i]?.seen;
    if (scene.seen && !pinned) scene.finish();
    return scene;
  });
  // The card is in sight before its first chapter begins, so it already shows the top of it
  if (pinned && !journey.querySelector(".now")) scenes[0].el.classList.add("now");
  watch = new IntersectionObserver((entries) => {
    const at = entries.filter((e) => e.isIntersecting).at(-1);
    if (!at) return;
    const i = chapters.indexOf(at.target.closest(".chapter"));
    if (i >= 0) enter(i);
    else if (!at.target.matches(".hero")) enter(chapters.length - 1);
    else if (playing) enter(0);
  }, { rootMargin: pinned ? "-50% 0px" : "-20% 0px -35%" });
  chapters.forEach((chapter) => watch.observe(chapter.querySelector(pinned ? ".say" : ".scene")));
  if (pinned) {
    // After a jump past the journey, its one card must not keep a chapter from the other end
    document.querySelectorAll(".hero,.note,.block,footer").forEach((part) => watch.observe(part));
    return;
  }
  // A card met from below was jumped over, and one met while paused does not play by itself:
  // both stand there finished instead of half empty
  behind = new IntersectionObserver((entries) => entries.forEach((e) => {
    const scene = scenes.find(({ el }) => el === e.target);
    if (!e.isIntersecting || scene.seen || (e.boundingClientRect.top >= 0 && !paused)) return;
    scene.finish();
    scene.seen = true;
  }));
  scenes.forEach(({ el }) => behind.observe(el));
}

/* Hero voice, then the chapters */
const voice = $("voice");
const talkLines = [...$("talk-scene").querySelectorAll(".talk li")];
fill(voice, 96);
draw(voice, calm ? "line" : "voice");

if (calm) {
  // Reduced motion: the page as written, finished, with the thread drawn once
  chapters.forEach((chapter) => {
    const strip = chapter.querySelector(".strip");
    fill(strip);
    draw(strip, chapter.querySelector(".scene").dataset.thread.split(":").at(-1));
  });
} else {
  if (glass($("glass"))) voice.parentElement.classList.add("lit");
  else setTimeout(() => draw(voice, "line"), 4200);
  document.documentElement.classList.add("live");
  journey.querySelectorAll(".talk p").forEach((p) => {
    p.replaceChildren(...p.textContent.split(" ").flatMap((text, i) => {
      const word = document.createElement("span");
      word.className = "word";
      word.style.setProperty("--w", i);
      word.textContent = text;
      return i ? [" ", word] : [word];
    }));
  });
  setUp();
  new IntersectionObserver(([e]) => {
    away = !e.isIntersecting;
    if (away) hush();
    else wake();
  }).observe(journey);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) hush();
    else wake();
  });
  const lead = () => { // the hero line reaches exactly down to the rail
    const drop = journey.getBoundingClientRect().top - voice.parentElement.getBoundingClientRect().bottom;
    document.documentElement.style.setProperty("--drop", `${Math.max(0, drop)}px`);
  };
  document.fonts.ready.then(lead);
  addEventListener("resize", () => {
    lead();
    const said = talkLines.filter((line) => line.matches(".on")).at(-1);
    if (said) scenes[2].follow(said);
  });
  wide.addEventListener("change", () => { setUp(); lead(); });
}

/* Controls */
function setPaused(on) {
  paused = on;
  journey.classList.toggle("held", on);
  if (canSpeak) speechSynthesis[on ? "pause" : "resume"]();
  wake();
}
function setSound(on) {
  sound = on;
  if (!on) hush();
  // Phones allow speech only once it has begun inside a tap, and the first line comes later
  else if (canSpeak) speechSynthesis.speak(new SpeechSynthesisUtterance(""));
  $("sound").setAttribute("aria-pressed", String(on));
  $("sound").textContent = on ? "Sound on" : "Sound off";
}
function readAloud([line, ...rest]) { // reduced motion: only the voice, with a way to stop it
  if (line) speak(line, () => readAloud(rest));
  journey.classList.toggle("aloud", Boolean(talking));
}
$("pause").addEventListener("click", () => {
  if (!playing?.done) { setPaused(!paused); return; }
  replay();
  setPaused(false);
});
$("sound").addEventListener("click", () => {
  setSound(!sound);
  if (calm) readAloud([]);
});
document.querySelectorAll("[data-hear]").forEach((button) => button.addEventListener("click", () => {
  setPaused(false);
  setSound(true);
  $("talk").scrollIntoView({ behavior: "instant" }); // a smooth ride would play the chapters on the way
  if (calm) { readAloud(talkLines); return; }
  scenes[2].seen = false;
  if (playing === scenes[2]) playing = null;
  enter(2);
}));
addEventListener("pagehide", hush);
if (canSpeak) speechSynthesis.getVoices(); // some browsers load voices only after the first ask

/* Page motion */
const bar = $("top");
const frost = () => bar.classList.toggle("moved", scrollY > 24);
addEventListener("scroll", frost, { passive: true });
frost();
new IntersectionObserver(([e]) => {
  bar.classList.toggle("night", e.isIntersecting || e.boundingClientRect.top < 0);
}, { rootMargin: "0px 0px -96%" }).observe(document.querySelector("footer"));

const seen = new IntersectionObserver((entries) => {
  entries.filter((e) => e.isIntersecting).forEach(({ target }) => {
    (target.closest(".minute") ?? target).classList.add("in");
    seen.unobserve(target);
  });
}, { rootMargin: "0px 0px -8%" });
document.querySelectorAll(".block, .finale").forEach((section) => {
  // Each group comes in as one wave: the gaps shrink, and the heading, which leads, travels furthest
  section.querySelectorAll(".h, .plans>li, .stack div, .faq details, .ask-plan, .end, .finale .btn").forEach((part) => {
    part.classList.add("reveal");
    const place = part.matches(".h, .end") ? 0 : [...part.parentElement.children].indexOf(part) + 1;
    part.style.setProperty("--wait", `${Math.round(110 * Math.sqrt(place))}ms`);
    seen.observe(part);
  });
});
seen.observe(document.querySelector(".minute .halves")); // plays once its bars are fully in view
