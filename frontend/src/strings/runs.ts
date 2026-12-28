import type { Schemas } from "../api/client.ts";

const states: Record<Schemas["RunState"], string> = {
  live: "Under way",
  finished: "Finished",
  stopped: "Stopped",
};

const exclusions: Record<Schemas["Exclusion"], string> = {
  suppressed: "Asked not to be contacted",
  no_consent: "Has not agreed to AI calls",
  in_open_run: "Already in another call round, or on a call now",
};

const refusals: Record<Schemas["NotCalled"], string> = {
  stopped: "These calls were stopped first",
  suppressed: "Asked not to be contacted",
  earlier_call_unread:
    "An earlier call could not be read, so they may have asked not to be called again",
  no_consent: "Withdrew their consent",
  already_reached: "Already reached",
  too_many_attempts: "Called twice already",
  calls_off: "Calls were switched off",
  not_declared: "Our number is not declared for automated calls",
  not_set_up: "No phone number was set up",
  not_allowed: "Phone calls are not switched on for your business",
  spend_cap: "The spend cap was reached",
  out_of_credits: "The voice credits ran out",
  refused_by_provider: "The voice service refused the call",
  worker_stopped: "The call could not be prepared",
};

const sources: Record<Schemas["CallSource"], string> = {
  phone: "Dialled by phone",
  browser: "Calls started in the browser",
};

function people(count: number): string {
  return count === 1 ? "1 person" : `${count} people`;
}

export const runs = {
  title: "Call people",
  intro: "Each call round calls the people you chose, with one playbook.",
  empty: { title: "No call rounds yet", text: "An owner starts call rounds." },
  emptyForOwner: "Choose who to call and what to ask. You read the plan before anything rings.",
  howItWorks: {
    title: "How a call round works",
    steps: [
      { title: "Choose the playbook", text: "It decides what is said and asked." },
      { title: "Choose the people", text: "Only people who agreed to AI calls are called." },
      {
        title: "Read the plan and start",
        text: "You see who is called and the highest cost first.",
      },
    ],
  },
  newRound: "New call round",
  callThese: "Call these people",
  callThis: "Call this person",
  /** Some of the chosen did not agree to calls. */
  callAgreed: (count: number) => `Call the ${count} who agreed`,
  people,
  states,
  refusals,
  sources,

  playbook: "Playbook",
  created: "Launched",
  progress: "Progress",
  waiting: "Waiting",
  state: "State",
  reached: (reached: number, all: number) => `${reached} of ${all} reached`,
  reachedOf: (reached: number, all: number) => `${reached} of ${all}`,
  reachedWord: "reached",
  whatTheySaid: "What they said",
  whatTheySaidOf: (playbook: string) => `What they said: ${playbook}`,
  allAnswers: "All answers to this playbook on these days, not only from this round.",
  planAgain: (count: number) =>
    count === 1 ? "Plan a call to this person" : `Plan calls to these ${count}`,
  planAgainNote: "Nobody is called yet. You see the plan first.",
  notReached: (count: number) => `${people(count)} not reached`,
  unknown: (count: number) =>
    count === 1
      ? "1 result is unknown and is left out."
      : `${count} results are unknown and are left out.`,

  plan: {
    intro: "Choose who to call and what to say. Nothing starts until you launch it.",
    playbookStep: "What is the call about?",
    peopleStep: "Who should be called?",
    messageStep: "Anything to add?",
    reviewStep: "Check and launch",
    noPlaybooks: "No playbook calls people yet",
    noPlaybooksHint: "Publish one that calls people first.",
    openPlaybooks: "Open playbooks",
    who: "Who to call",
    ways: { everyone: "Everyone", filter: "A group", chosen: "Chosen people" },
    everyoneHint: "Every contact who may be called.",
    filterHint: "All who match a search or a type.",
    chosenHint: "You tick them one by one.",
    chosen: (count: number) => `${people(count)} chosen`,
    remove: (who: string) => `Remove ${who}`,
    clear: "Remove all",
    message: "Add something to say (optional)",
    messageHint:
      "Up to 300 characters. The agent says it word for word, after it has said that it is an AI and that the call is recorded. No phone numbers or web addresses.",
    messageLeft: (left: number) => `${left} characters left`,
    choosePlaybook: "Choose a playbook first.",
    choosePeople: "Choose people, and you see here who will be called.",
  },

  review: {
    called: "Will be called",
    willBeCalled: "will be called",
    leftOut: "Left out",
    cost: "Highest cost",
    costNote: "If every call lasts the full 3 minutes",
    ofAll: (count: number, all: number) => `${count} of ${all} people can be called`,
    opening: "Each person first hears",
    cannotDial: (why: string) =>
      `${why} Launching rings nobody's phone: you start each call in the browser and play the person.`,
    overCap: "These calls could pass the spend cap. Choose fewer people.",
    fixMessage: "Change your message first. The reason is shown there.",
    nobody: "Nobody in this selection can be called.",
    exclusions,
    first: (shown: number, all: number) => `First ${shown} of ${all}`,
    updating: "Updating",
    launch: (count: number) => `Call ${people(count)}`,
    launchBrowser: (count: number) => `Launch for ${people(count)}`,
  },

  launch: {
    title: (count: number) => `Call ${people(count)}?`,
    phone:
      "Anueron dials them between 10 AM and 7 PM. You can stop these calls, but a call that has started cannot be taken back.",
    browser: "No phone rings. Each call waits until you start it in the browser.",
    cost: (amount: string) => `It costs ${amount} at most.`,
    notAdvertising: "These calls are not advertising. They are about something people agreed to.",
    done: "Call round launched.",
  },

  run: {
    one: "Call round",
    version: (version: number) => `Version ${version} of the playbook`,
    message: "Your message:",
    stoppedAt: (time: string) => `Stopped ${time}`,
    notCalled: "Not called",
    settling: "This page updates by itself while the calls are under way.",
    counts: {
      live: "So far",
      finished: "How it went",
      stopped: "Until it was stopped",
    } satisfies Record<Schemas["RunState"], string>,
    people: "People",
    noPeople: "Nobody is in this call round.",
    person: "Person",
    result: "Result",
    became: "What came of it",
    openCall: "Open the call",
    call: "Call in the browser",
    next: (who: string) => `Next: ${who}`,
    nextHint: "No phone rings. You play this person in your browser.",
    callNext: "Start their call",
    stop: "Stop these calls",
    stopTitle: "Stop these calls?",
    stopText:
      "Nobody else is called. A call that is going on now ends by itself. A stopped call round cannot be started again.",
    stopped: "Stopped.",
  },

  call: {
    title: (who: string) => `Call ${who}`,
    start: "Start the call",
    counts: "It counts as one of the two attempts for this person.",
    back: "Back to the call round",
  },
};
