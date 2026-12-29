export const plan = {
  title: "Plans",
  comingSoon: "Paid plans are coming soon.",
  untilThen:
    "Until then your account is free. Reading calls, approving and setting up have no limit.",
  nothingChanges: "Nothing changes for your business today.",
  now: {
    label: "What you have now",
    unused: {
      title: (calls: number) =>
        calls === 1 ? "You have 1 free call left" : `You have ${calls} free calls left`,
      text: (minutes: number) =>
        `Talk to one of your playbooks in this browser, for up to ${minutes} minutes a call.`,
      action: "Go to the test call",
    },
    used: {
      title: "Your free calls are used",
      text: "The recordings and what was said stay in Calls.",
      action: "Open Calls",
    },
    full: {
      title: "Your account is fully switched on",
      text: (minutes: number) => `One call lasts up to ${minutes} minutes.`,
    },
    failed: "What you have now could not be loaded.",
    tryAgain: "Try again.",
  },
  paid: {
    title: "Paid plans",
    tag: "Coming soon",
    note: "These are the planned prices. Every started minute counts: a call of 1 min 20 s uses 2 minutes.",
    /** The landing page repeats these by hand. Change both together. */
    plans: [
      {
        name: "Single",
        audience: "For 1 business",
        price: "₹3,999",
        terms: "a month + GST",
        holds: ["300 minutes a month", "1 phone number", "Up to 3 minutes a call"],
      },
      {
        name: "Multi",
        audience: "For up to 3 businesses",
        price: "₹10,000",
        terms: "a month + GST",
        holds: [
          "1,000 minutes a month, shared",
          "3 phone numbers",
          "Up to 3 minutes a call",
          "Own sign-in for each business",
        ],
      },
      {
        name: "Enterprise",
        audience: "For more than 3 businesses",
        price: "Own terms",
        terms: "agreed with you",
        holds: ["Minutes and phone numbers to fit"],
      },
    ],
  },
  contact: {
    title: "Want one of these plans?",
    text: "Write to us and say which one fits your business. There is nothing to pay in the app.",
    address: "Address:",
    action: "Contact us",
    subject: "Anueron plans",
    unknown: "Ask whoever runs this service.",
  },
  signUp:
    "Free: 3 calls in your browser, up to 2 minutes each. Paid plans for more calls are coming soon.",
  /** Where a browser call starts. */
  callsLeft: (calls: number, minutes: number) =>
    calls === 1
      ? `1 free call left, up to ${minutes} minutes`
      : `${calls} free calls left, up to ${minutes} minutes each`,
  whenUsed: "A call counts once you are connected, also if you end it early.",
  callUsed: "Your free calls are used. Paid plans are coming soon.",
  seePlans: "See the plans",
};
