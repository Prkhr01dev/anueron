import { counted } from "./counted.ts";

export const alerts = {
  title: "Alerts",
  /** The bell's name. `unseen` is a number, or one such as "20+". Empty when all were seen. */
  bell: (unseen: string) => (unseen ? `Alerts, ${unseen} new` : "Alerts"),
  countNew: (unseen: string) => `${unseen} new`,
  empty: "Nothing waits for a decision. A new request from a call appears here.",
  wants: " wants ",
  needsChecking: "Some details need checking.",
  isNew: "New",
  openAll: "Open all in Approvals",
  one: "Open the request",
  many: "Open Approvals",
  arrived: (count: number, isMore: boolean) =>
    isMore
      ? `More than ${count} new requests are waiting.`
      : `${counted(count, "new request is", "new requests are")} waiting.`,

  device: {
    title: "Alerts on this device",
    off: "Get an alert while this page is open in the background. It shows no name, number or product.",
    on: "On, while this page stays open in a tab. Nothing arrives once it is closed.",
    turnOn: "Turn on alerts",
    turnOff: "Turn off alerts",
    blocked: "Your browser blocks alerts from this site. You can allow them in its site settings.",
    unsupported: "This browser cannot show alerts from this page.",
  },
  // A lock screen can be seen by others, so these never say who asks or for what.
  notice: {
    ready: "Alerts are on.",
    one: "A new request is waiting.",
    many: "New requests are waiting.",
  },
};
