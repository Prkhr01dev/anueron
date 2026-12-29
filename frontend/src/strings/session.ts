export const session = {
  /** Beside the form. Only what the product does, in the order it does it. */
  promise: {
    label: "How every call begins",
    words: "हेलो! मैं शुभ। नमस्ते, मैं आपकी दुकान का AI असिस्टेंट बोल रहा हूँ। यह कॉल रिकॉर्ड की जा रही है।",
    steps: [
      { icon: "calls", title: "It does the phone work", text: "In Hindi and in English." },
      {
        icon: "message",
        title: "It writes down what was said",
        text: "Every detail opens the words behind it.",
      },
      {
        icon: "approvals",
        title: "You decide",
        text: "Nothing is ordered until a person approves it.",
      },
    ],
  } as const,
  welcome: "Welcome back.",
  signIn: "Sign in",
  signInIntro: "Accounts are by invitation. Ask the owner if you need one.",
  signOut: "Sign out",
  email: "Email",
  password: "Password",
  show: "Show",
  hide: "Hide",
  showPassword: "Show password",
  hidePassword: "Hide password",
  signUp: "Create account",
  signUpIntro: "Choose a password to accept your invitation.",
  newPassword: "New password",
  passwordRules: {
    length: "At least 12 characters",
    variety: "At least 5 different characters",
    product: "Does not contain “Anueron”",
    email: "Does not contain the name in your email",
  },
  ruleKept: "(done)",
  ruleUnknown: "(checked when you save)",
  noInvitation:
    "This page needs an invitation link. Open the link you were sent again, or ask the owner for a new one.",
  openAgain:
    "Open your invitation link again. For your safety this page does not keep it. If the link does not work any more, ask the owner for a new one.",
  toSignIn: "Go to sign in",
  forgot: "Forgot your password?",
  forgotHelp:
    "Ask the person who runs this service for you. They can give you a link to set a new one.",
  reset: {
    title: "Set a new password",
    intro: "The link works once. Saving a new password signs you out on all your other devices.",
    save: "Save and sign in",
    none: "This page needs a link to set a new password. Open the link you were sent again, or ask the person who runs this service for a new one.",
  },
  newHere: "New here?",
  business: {
    title: "Create your business account",
    intro: "You will be the owner. You can invite your team later.",
    name: "Business name",
    nameHint: "Your team sees it here. What callers hear is set in each playbook.",
    emailHint: "You sign in with it. We do not send you a message to confirm it.",
    create: "Create account",
    creating: "Creating your account",
    haveAccount: "Already have an account?",
  },
  roles: { owner: "Owner", manager: "Manager", demo: "Demo visitor" },
};
