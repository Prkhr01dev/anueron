import type { Schemas } from "../api/client.ts";
import { hourOfDay } from "../format.ts";

const states: Record<Schemas["CallState"], string> = {
  queued: "Waiting to connect",
  cancelled: "Cancelled",
  dialing: "Dialling",
  dial_unknown: "Outcome unknown",
  in_progress: "In progress",
  processing: "Processing",
  completed: "Completed",
  ended_early: "Ended early",
  not_reached: "Not reached",
};

/** What the counts on Today are made of. */
const outcomes: Record<Schemas["CallOutcome"], string> = {
  attempted: "Attempted",
  connected: "Connected",
  completed: "Completed",
  ended_early: "Ended early",
  not_reached: "Not reached",
  processing: "Still processing",
};

const directions: Record<Schemas["CallSummary"]["direction"], string> = {
  inbound: "Incoming",
  outbound: "Outgoing",
};

const sources: Record<Schemas["CallSource"], string> = {
  phone: "Phone",
  browser: "Browser test",
};

const speakers: Record<Schemas["Speaker"], string> = {
  agent: "AI agent",
  contact: "Caller",
};

/** Why a test call ended. The first five are the server's words, in `calls/relay.py`. */
const ends = {
  completed: "The call has ended.",
  not_allowed:
    "This call was stopped, probably because you were signed out or your access changed. Sign in again before the next call.",
  time_limit: "The call reached its time limit and was ended.",
  unavailable:
    "The voice service could not be reached, so the call did not start. Wait a minute, then start again.",
  no_credits:
    "The Sarvam account has no credits left, so the call did not start. Tell whoever runs this service.",
  dropped:
    "The voice service stopped answering, so the call ended early. What was said until then is being written down.",
  no_microphone:
    "The browser did not let this page use the microphone. Allow it for this site in your browser, then start again.",
  microphone_missing:
    "No microphone was found, so no call was started. Connect one, then start again.",
  microphone_busy:
    "The microphone could not be opened, so no call was started. Another app may be using it. Close that app, then start again.",
  lost: "The connection to our server was lost, so the call ended. Check your internet before the next call.",
  not_connected: "You ended this before the call connected.",
};

const jobs: Record<string, string> = {
  fetch_recording: "The recording could not be fetched",
  transcribe: "The transcript could not be written",
  find_opt_out:
    "Nobody could check whether they asked not to be called again, so their phone is not dialled",
  extract: "The details could not be taken from the transcript",
  verify: "The details could not be checked",
};

/** What is left of the call, and what a person can do. Nothing tries the step again by itself. */
const afterJobs: Record<string, string> = {
  fetch_recording:
    "So nothing from this call was written down, and it made no request. Ask the caller again, or make a new test call.",
  transcribe:
    "So no details were taken from it, and it made no request. If the recording is below, an owner can listen to it.",
  find_opt_out: "Read the conversation below, or let an owner listen to the recording.",
  extract:
    "So it made no request. The conversation is saved below. Read it to see what they asked for.",
  verify:
    "So it made no request. The conversation is saved below. Read it to see what they asked for.",
};

const jobErrors: Record<string, string> = {
  no_recording: "there is no recording for this call",
  recording_not_ready: "the voice service never had it ready",
  recording_not_wav: "the file was not a usable recording",
  recording_incomplete: "the file was incomplete",
  recording_not_stereo_16_bit: "the recording is in a format we cannot read",
  recording_too_long: "the recording is too long",
  recording_too_large: "the recording is too large",
  transcription_failed: "the speech service failed",
  transcription_incomplete: "the speech service returned only a part",
  transcription_without_times: "the speech service left out the times",
  no_transcript: "there is no transcript to read",
  model_answer_cut: "the AI model's answer was cut off",
  model_did_not_answer: "the AI model did not answer",
  model_bad_answer: "the AI model's answer could not be used",
  sarvam_bad_reply: "Sarvam sent an answer we cannot read",
  spend_cap: "the spending limit was reached",
  daily_spend_cap: "today's spending limit for this service was reached",
  business_spend_cap: "your business has reached its spending limit",
  sarvam_timeout: "Sarvam did not answer in time",
  sarvam_unreachable: "Sarvam could not be reached",
  sarvam_401: "Sarvam refused our server's request",
  sarvam_402: "the Sarvam account has no credits left",
  sarvam_403: "Sarvam refused our server's request",
  sarvam_429: "Sarvam was getting too many requests",
  sarvam_500: "Sarvam had a problem",
  sarvam_502: "Sarvam had a problem",
  sarvam_503: "Sarvam had a problem",
  worker_stopped: "our server was interrupted each time it tried",
  job_timeout: "it took too long",
  unexpected: "something went wrong on our server",
};

const paused: Record<Schemas["Pause"], string> = {
  spending_limit:
    "Reading this call is paused, because the spending limit is reached. It goes on by itself once the limit is raised.",
  daily_limit:
    "Reading this call is paused, because today’s spending limit is reached. It goes on by itself tomorrow.",
  no_credits:
    "Reading this call is paused, because the Sarvam account has no credits left. It goes on by itself once credits are added.",
};

export const calls = {
  title: "Calls",
  call: "Call",
  optOut: {
    asked: "The contact asked not to be called again.",
    unsure: "The contact may have asked not to be called again. Listen to these words.",
    effects: {
      stopped: "Calls and messages to this number are stopped.",
      test_call: "This was a test call, so no number was stopped.",
      number_unknown: "The number was hidden, so it could not be stopped.",
    } satisfies Record<Schemas["OptOutEffect"], string>,
  },
  headline: {
    unfinished: "The call is still being worked on.",
    states: {
      queued: "Waiting to connect.",
      cancelled: "The call was cancelled.",
      dialing: "Dialling now.",
      dial_unknown: "Nobody knows whether the phone rang.",
      in_progress: "On the call now.",
      processing: "The call is being processed.",
      completed: "The call led to no request.",
      ended_early: "The call ended early and led to no request.",
      not_reached: "They could not be reached.",
    } satisfies Record<Schemas["CallState"], string>,
    decisions: {
      needs_review: "Waiting for a decision.",
      ready: "Waiting for a decision.",
      approved: "Approved.",
      declined: "Declined.",
    } satisfies Record<Schemas["ProposalStatus"], string>,
    andMore: (count: number) => ` and ${count} more`,
  },
  /** Whether the manager answered a caller who asked for a person. Null says nothing. */
  manager: {
    tookNote: "The manager took this call. Our record ends where the agent passed it on.",
    missed: "The manager did not answer. Call back.",
  },
  became: "What came of it",
  callBack: {
    and: "and",
    andOthers: "and others",
    missed: "asked for the manager, and nobody answered. Call back.",
  },
  allCalls: "All calls",
  search: "Search by contact",
  searchIn: "Search in",
  searchModes: { names: "Names", words: "Words they said" },
  words: {
    label: "Search what people said",
    placeholder: "What did they say?",
    search: "Search",
    hint: "Say it in your own words, then press Enter. All calls are searched.",
    note: "The closest passages. Not every one is about it.",
    none: "Nobody said this in these calls.",
    open: "Go to the words",
  },
  contact: "Contact",
  time: "Time",
  openRequest: "Open the request",
  stateFilter: "State",
  states,
  directions,
  sources,
  empty: { title: "No calls yet", text: "Start a test call to hear how your playbook sounds." },
  noMatch: "No calls match",
  /** Filters that only a number on the dashboard sets. */
  linked: {
    step: "Got as far as",
    steps: {
      completed: "Completed",
      request: "A request",
      approved: "An approved request",
      order: "An order",
    } satisfies Record<Schemas["CallStep"], string>,
    need: "Needs",
    needs: {
      value_check: "A check of an unclear answer",
      reading: "Somebody to listen, it could not be read",
    } satisfies Record<Schemas["CallNeed"], string>,
    value: "Has an answer that is",
    values: {
      verified: "Confirmed",
      needs_review: "To be checked",
      not_stated: "Not said",
      refused: "Refused",
    } satisfies Record<Schemas["ValueStatus"], string>,
    recording: "Recording",
    recorded: "Saved",
    weekday: "Weekday",
    hour: "Hour",
    between: hourOfDay,
  },
  outcomeFilter: "Result",
  outcomes,
  dayFilter: "Day",
  startTest: "Start a test call",
  speakers,

  about: "About this call",
  nothingKept: "This call has no recording, no transcript and no answers.",
  openContact: "Open the contact",
  allTheirs: "All their calls",
  playbook: (name: string, version: number) => `${name}, version ${version}`,
  playbookLabel: "Playbook",
  direction: "Direction",
  source: "Source",
  started: "Started",
  notStarted: "Not started",
  length: "Length",
  cost: "Cost",
  upTo: (amount: string) => `Up to ${amount}`,

  settling: "This page updates by itself until the call is processed.",
  outcomeUnknown:
    "The dialling request got no answer, so the phone may or may not have rung. It is never repeated by itself.",
  failed: (job: string, error: string) =>
    `${jobs[job] ?? "A step after the call failed"}: ${jobErrors[error] ?? "an unexpected problem"}.`,
  paused,
  afterFailure: (job: string) => afterJobs[job],
  /** Only for a cause that has no words here, so that somebody can still look it up. */
  failureCode: (error: string) => (Object.hasOwn(jobErrors, error) ? undefined : `Code: ${error}`),

  recordingFailed: "The recording could not be played. Reload the page and try again.",
  noRecording: "No recording is saved for this call.",
  recordingLater: "The recording appears here after it has been fetched.",
  ownersListen: "Only an owner can play the recording.",
  playRecording: "Play the recording",
  pauseRecording: "Pause the recording",
  transcript: "Conversation",
  transcriptHint: "Choose a line to hear it.",
  noTranscript: "There is no transcript for this call.",
  transcriptLater: "The transcript appears here after the call has been processed.",

  test: {
    title: "Test call",
    intro: "Talk to a playbook in this browser. You play the caller.",
    cost: "It is recorded, and uses paid voice credits for as long as it is connected.",
    recorded: "It is recorded.",
    microphone: "Your browser asks for the microphone first. Nothing starts until you allow it.",
    before: "Good to know",
    willAsk: "It will ask you",
    afterwards: "Nothing is ordered in a call. You see the result afterwards.",
    tags: {
      asking: "Not started",
      connecting: "Connecting",
      connected: "On call",
      ending: "Ending",
      ended: "Ended",
    },
    choose: "Who should answer?",
    change: "Change",
    chosen: "Done",
    playbook: "Playbook",
    version: "Version",
    versionName: (version: number, isPublished: boolean) =>
      `Version ${version}, ${isPublished ? "published" : "draft"}`,
    opening: "You will first hear",
    noPlaybooks: "Describe your calls first. Then you can talk to the result here.",
    start: "Start the call",
    notLoaded:
      "The part of the app that makes calls could not be loaded, so no call was started. Reload the page and try again.",
    call: "The call",
    phases: {
      asking: "Waiting for the microphone",
      connecting: "Connecting",
      connected: "Connected. Speak now.",
      ending: "Ending the call",
      ended: "Ended",
    },
    elapsed: "Time",
    left: (time: string) => `${time} left`,
    endsIn: (seconds: number) =>
      `The call ends by itself in ${seconds} ${seconds === 1 ? "second" : "seconds"}.`,
    end: "End call",
    mute: "Mute",
    unmute: "Unmute",
    muted: "Microphone muted. The agent cannot hear you.",
    unmuted: "Microphone on.",
    leaving: "Leaving this page ends the call.",
    captions: "Live captions",
    captionsHint:
      "Captions are a rough guide. The transcript is written from the recording afterwards.",
    noCaptions: "Nothing has been said yet.",
    you: "You",
    agent: "AI agent",
    ends,
    after: {
      free: "That was your last free call.",
      freeLimit: (minutes: number) => `It reached its ${minutes} minutes, so it ended by itself.`,
      limit: (minutes: number) => `The call reached its ${minutes} minutes and ended.`,
      reading: "What was said is being written down.",
    },
    reserved: "It ended before the agent was ready. It may cost up to one minute.",
    open: "Open this call",
    another: "Start another",
  },
};
