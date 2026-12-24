const $ = (id) => document.getElementById(id);
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const lines = [...$("talk").children];
const messages = [...document.querySelectorAll(".chat li")];
const STOCK = 140;
const ORDERS = [[10, "दस"], [20, "बीस"], [50, "पचास"]];
const EASE = "cubic-bezier(.23,1,.32,1)";

let run = 0; // goes up when the demo restarts, so the older run stops itself
let paused = false;
let sound = false; // browsers block sound until the visitor asks for it
let utterance = null; // kept here because browsers can drop one that is still speaking

/* The demo moves only while its card is on screen and nobody has paused it */
const onScreen = new Set();
const cards = new IntersectionObserver((entries) => entries.forEach((e) => {
  if (e.isIntersecting) onScreen.add(e.target.id);
  else onScreen.delete(e.target.id);
}), { threshold: 0.3 });
["call", "order", "wa"].forEach((id) => cards.observe($(id)));

class Stopped extends Error {}
async function hold(ms, card, mine) {
  let left = ms;
  do {
    await new Promise((done) => setTimeout(done, 50));
    if (mine !== run) throw new Stopped();
    if (!paused && !document.hidden && onScreen.has(card)) left -= 50;
  } while (left > 0);
}

/* Waveform: moves only while someone is speaking */
const wave = $("wave");
for (let i = 0; i < 56; i++) {
  const bar = document.createElement("i");
  const swell = Math.abs(Math.sin(i * 0.55) * Math.cos(i * 0.21));
  bar.style.setProperty("--h", `${14 + Math.round(swell * 80)}%`);
  bar.style.setProperty("--d", `${-(i % 7) * 0.1}s`);
  wave.append(bar);
}
const bars = [...wave.children];

function setWave(on) {
  if (on === $("call").classList.contains("playing")) return;
  const from = bars.map((bar) => getComputedStyle(bar).transform);
  $("call").classList.toggle("playing", on);
  if (on || calm) return;
  bars.forEach((bar, i) => bar.animate(
    [{ transform: from[i] }, { transform: "scaleY(.3)" }],
    { duration: 250, easing: EASE },
  ));
}

/* Voice: the visitor's own device reads the lines; without a Hindi voice they stay silent */
const canSpeak = "speechSynthesis" in window;
const hush = () => { if (canSpeak) speechSynthesis.cancel(); };

function speak(text, isShop) {
  const voices = canSpeak ? speechSynthesis.getVoices() : [];
  const voice = voices.find((v) => v.lang.startsWith("hi") && v.localService);
  if (!sound || !voice) return { done: true };
  const state = { done: false };
  utterance = new SpeechSynthesisUtterance(text);
  utterance.voice = voice;
  utterance.lang = voice.lang;
  utterance.pitch = isShop ? 0.7 : 1.1;
  utterance.onend = utterance.onerror = () => { state.done = true; };
  speechSynthesis.speak(utterance);
  return state;
}

function splitWords(p) {
  const words = p.textContent.split(" ").map((text) => {
    const span = document.createElement("span");
    span.className = "word";
    span.textContent = text;
    return span;
  });
  p.replaceChildren(...words.flatMap((word, i) => (i ? [" ", word] : [word])));
  return words;
}

function setLine(index, hindi, english) {
  lines[index].querySelector("p").textContent = hindi;
  lines[index].querySelector("small").textContent = english;
}

async function sayLine(index, mine) {
  const line = lines[index];
  const p = line.querySelector("p");
  const text = p.textContent;
  const words = splitWords(p);
  line.classList.remove("off");
  setWave(true);
  const voice = speak(text, line.classList.contains("shop"));
  for (const word of words) {
    word.classList.add("heard");
    await hold(260, "call", mine);
  }
  // The limit covers browsers that never report the end of speech
  for (let i = 0; i < 40 && !voice.done; i++) await hold(100, "call", mine);
  setWave(false);
  await hold(350, "call", mine);
}

/* Order */
function setOrder(state, qty) {
  const [label, tone, hint] = {
    calling: ["Listening", "none", "The order fills in from the call."],
    ready: ["Waiting for the manager", "wait", `The caller confirmed ${qty} packets.`],
    proof: ["Waiting for the manager", "wait", `${qty} comes from these words on the call.`],
    approved: ["Approved", "ok", "The manager approved. Stock is updated."],
  }[state];
  $("state").textContent = label;
  $("state").className = `tag ${tone}`;
  $("qtyhint").textContent = hint;
  $("qty").textContent = qty || "–";
  $("qty").className = `qty ${qty ? "" : "none"} ${state === "proof" ? "on" : ""}`;
  $("stock").textContent = state === "approved" ? STOCK - qty : STOCK;
  $("approve").textContent = state === "approved" ? "Order approved" : "Approve order";
  $("approve").classList.toggle("off", state === "calling" || state === "approved");
  $("decline").classList.toggle("off", state === "calling" || state === "approved");
  lines.forEach((line) => line.classList.toggle("said", state === "proof" && "proof" in line.dataset));
}

/* WhatsApp */
function fillMessages(qty) {
  $("toshop").textContent = `ऑर्डर पक्का: वॉशिंग पाउडर 1 kg, ${qty} पैकेट।`;
  $("toowner").textContent = `Shop 04: ${qty} packets approved. ${STOCK - qty} left in stock.`;
  const now = new Date().toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });
  messages.forEach((message) => { message.querySelector("time").textContent = now; });
}

function setTicks(message, text, read) {
  const ticks = message.querySelector(".ticks");
  ticks.textContent = text;
  ticks.classList.toggle("read", read);
}

/* One full story: call, order, approval, WhatsApp */
function clearStage([qty, word]) {
  hush();
  setWave(false);
  lines.forEach((line) => line.classList.add("off"));
  messages.forEach((message) => message.classList.add("off"));
  $("wa").classList.remove("sent");
  $("wastate").textContent = "Waiting";
  $("calltitle").textContent = "Shop 04 is calling";
  $("clock").textContent = "00:00";
  $("approve").classList.remove("tap");
  setLine(1, `${word} पैकेट वॉशिंग पाउडर भेज दो।`, `Send ${qty} packets of washing powder.`);
  setLine(2, `एक किलो वाले ${word} पैकेट, सही है?`, `${qty} of the 1 kg packets, is that right?`);
  setOrder("calling", 0);
}

async function runClock(mine, call) {
  for (let s = 0; call.live; s++) {
    $("clock").textContent = `00:${String(s).padStart(2, "0")}`;
    await hold(1000, "call", mine);
  }
}

async function playStory(order, mine) {
  const [qty] = order;
  clearStage(order);
  await hold(700, "call", mine);
  const call = { live: true };
  runClock(mine, call).catch(ignoreStop);
  await sayLine(0, mine);
  await sayLine(1, mine);
  setOrder("calling", qty);
  await sayLine(2, mine);
  await sayLine(3, mine);
  call.live = false;
  $("calltitle").textContent = "Call ended";

  setOrder("ready", qty);
  await hold(1200, "order", mine);
  setOrder("proof", qty);
  await hold(2400, "order", mine);
  setOrder("ready", qty);
  $("approve").classList.add("tap");
  await hold(350, "order", mine);
  $("approve").classList.remove("tap");
  setOrder("approved", qty);

  await hold(500, "wa", mine);
  fillMessages(qty);
  $("wa").classList.add("sent");
  $("wastate").textContent = "Sending";
  for (const message of messages) {
    setTicks(message, "✓", false);
    message.classList.remove("off");
    await hold(700, "wa", mine);
    setTicks(message, "✓✓", false);
  }
  $("wastate").textContent = "Delivered";
  await hold(1000, "wa", mine);
  messages.forEach((message) => setTicks(message, "✓✓", true));
  $("wastate").textContent = "Read";
  await hold(4500, "wa", mine);
}

function ignoreStop(error) {
  if (!(error instanceof Stopped)) throw error;
}

async function playForever() {
  const mine = ++run;
  try {
    for (let i = 0; ; i++) await playStory(ORDERS[i % ORDERS.length], mine);
  } catch (error) {
    ignoreStop(error);
  }
}

/* Reduced motion: show the finished story, nothing plays by itself */
function showResult() {
  clearStage(ORDERS[0]);
  lines.forEach((line) => line.classList.remove("off"));
  $("calltitle").textContent = "Call ended";
  $("clock").textContent = "00:12";
  setOrder("approved", ORDERS[0][0]);
  fillMessages(ORDERS[0][0]);
  messages.forEach((message) => { message.classList.remove("off"); setTicks(message, "✓✓", true); });
  $("wa").classList.add("sent");
  $("wastate").textContent = "Read";
  $("pause").hidden = true;
}

/* Optional controls */
function setSound(on) {
  sound = on;
  if (!on) hush();
  $("sound").setAttribute("aria-pressed", String(on));
  $("sound").textContent = on ? "Sound on" : "Sound off";
}
function setPaused(on) {
  paused = on;
  $("pause").textContent = on ? "Play" : "Pause";
  $("call").classList.toggle("paused", on);
  if (canSpeak) speechSynthesis[on ? "pause" : "resume"]();
}
function hear() {
  setPaused(false);
  $("pause").hidden = false;
  setSound(true);
  $("demo").scrollIntoView({ block: "start" });
  playForever();
}
$("sound").addEventListener("click", () => (calm && !sound ? hear() : setSound(!sound)));
$("pause").addEventListener("click", () => setPaused(!paused));
document.querySelectorAll("[data-hear]").forEach((button) => button.addEventListener("click", hear));
addEventListener("pagehide", hush);
if (canSpeak) speechSynthesis.getVoices(); // some browsers load voices only after the first ask

const tabs = [...document.querySelectorAll("[role=tab]")];
function pick(tab) {
  tabs.forEach((t) => {
    const on = t === tab;
    t.setAttribute("aria-selected", String(on));
    t.tabIndex = on ? 0 : -1;
    $(t.getAttribute("aria-controls")).hidden = !on;
  });
}
tabs.forEach((tab, i) => {
  tab.addEventListener("click", () => pick(tab));
  tab.addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    const next = tabs[(i + step + tabs.length) % tabs.length];
    pick(next);
    next.focus();
  });
});

/* Page motion */
const bar = $("top");
const footer = document.querySelector("footer");
const frost = () => {
  bar.classList.toggle("moved", scrollY > 24);
  bar.classList.toggle("night", footer.getBoundingClientRect().top < bar.offsetHeight / 2);
};
addEventListener("scroll", frost, { passive: true });
frost();

const seen = new IntersectionObserver((entries) => {
  entries.filter((e) => e.isIntersecting).forEach(({ target }) => {
    target.classList.add("in");
    seen.unobserve(target);
  });
}, { rootMargin: "0px 0px -8% 0px" });
document.querySelectorAll(".block, .proof, .finale").forEach((section) => {
  const parts = section.querySelectorAll(".h, .sub, .jobs, .states li, .day, .stack div, .faq, .end, .finale .btn");
  parts.forEach((part, i) => {
    part.classList.add("reveal");
    part.style.setProperty("--wait", `${Math.min(i * 60, 240)}ms`);
    seen.observe(part);
  });
});

if (calm) showResult();
else playForever();
