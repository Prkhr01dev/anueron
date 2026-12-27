import assert from "node:assert/strict";
import { test } from "node:test";
import { createHistory } from "./history.ts";

/** Entries, and traversals that arrive one by one after the call, as in a browser. */
function fakeBrowser(start: string) {
  const entries = [{ url: new URL(start, "http://localhost"), state: null as unknown }];
  const traversals: number[] = [];
  let index = 0;
  let onPopState = (): void => undefined;
  const entry = () => entries[index] ?? assert.fail("no such history entry");
  const add = (state: unknown, to: string) => {
    const url = new URL(to, entry().url);
    index += 1;
    entries.splice(index, Infinity, { url, state });
  };
  return {
    history: {
      get state() {
        return entry().state;
      },
      pushState: (state: unknown, _: string, to?: string | URL | null) => add(state, String(to)),
      replaceState(state: unknown, _: string, to?: string | URL | null) {
        entries[index] = { url: new URL(to ?? "", entry().url), state };
      },
      go: (steps = 0) => void traversals.push(steps),
    },
    location: {
      get pathname() {
        return entry().url.pathname;
      },
      get search() {
        return entry().url.search;
      },
      get href() {
        return entry().url.href;
      },
    },
    addEventListener(_: "popstate", listener: () => void) {
      onPopState = listener;
    },
    /** The person presses Back (-1) or Forward (1). Then everything that follows happens. */
    press(steps: number) {
      traversals.push(steps);
      this.settle();
    },
    settle() {
      for (let steps = traversals.shift(); steps !== undefined; steps = traversals.shift()) {
        index += steps;
        onPopState();
      }
    },
    followFragment(hash: string) {
      add(null, hash);
      onPopState();
    },
  };
}

/** Home, then the list, then the form, which is guarded. */
function openForm() {
  const browser = fakeBrowser("/");
  const app = createHistory(browser);
  app.navigate("/playbooks");
  app.navigate("/playbooks/1/edit");
  const questions: (() => void)[] = [];
  const release = app.guard((leave) => questions.push(leave));
  const agree = () => {
    questions.at(-1)?.();
    browser.settle();
  };
  const where = () => [app.shown().pathname, browser.location.pathname];
  return { app, browser, questions, release, agree, where };
}

test("a link waits for the answer, then goes there", () => {
  const { app, questions, agree, where } = openForm();
  app.navigate("/orders");
  assert.equal(questions.length, 1);
  assert.deepEqual(where(), ["/playbooks/1/edit", "/playbooks/1/edit"]);
  agree();
  assert.deepEqual(where(), ["/orders", "/orders"]);
});

test("staying after Back puts the address back and shows nothing else in between", () => {
  const { app, browser, questions, where } = openForm();
  const seen: string[] = [];
  app.subscribe(() => seen.push(app.shown().pathname));
  browser.press(-1);
  assert.equal(questions.length, 1);
  assert.deepEqual(where(), ["/playbooks/1/edit", "/playbooks/1/edit"]);
  assert.deepEqual(seen, []);
});

test("leaving after Back goes exactly where Back was heading", () => {
  const oneStep = openForm();
  oneStep.browser.press(-1);
  oneStep.agree();
  assert.deepEqual(oneStep.where(), ["/playbooks", "/playbooks"]);

  const twoSteps = openForm();
  twoSteps.browser.press(-2);
  twoSteps.agree();
  assert.deepEqual(twoSteps.where(), ["/", "/"]);
});

test("Back asks again after the person stayed once", () => {
  const { browser, questions, agree, where } = openForm();
  browser.press(-1);
  browser.press(-1);
  assert.equal(questions.length, 2);
  agree();
  assert.deepEqual(where(), ["/playbooks", "/playbooks"]);
});

test("Forward is guarded too", () => {
  const { app, browser, release, questions, where } = openForm();
  release();
  browser.press(-1);
  app.guard((leave) => questions.push(leave));
  browser.press(1);
  assert.equal(questions.length, 1);
  assert.deepEqual(where(), ["/playbooks", "/playbooks"]);
});

test("a released guard asks nothing", () => {
  const { app, browser, questions, release, where } = openForm();
  release();
  browser.press(-1);
  app.navigate("/orders");
  assert.equal(questions.length, 0);
  assert.deepEqual(where(), ["/orders", "/orders"]);
});

test("moving within the page is not leaving it", () => {
  const { app, browser, questions, where } = openForm();
  browser.followFragment("#main");
  app.navigate("/playbooks/1/edit?tab=2", { replace: true });
  browser.press(-1);
  assert.equal(questions.length, 0);
  browser.press(-1);
  assert.equal(questions.length, 1);
  assert.deepEqual(where(), ["/playbooks/1/edit", "/playbooks/1/edit"]);
});

test("after a reload, Back still finds its way", () => {
  const { browser } = openForm();
  const app = createHistory(browser);
  const questions: (() => void)[] = [];
  app.guard((leave) => questions.push(leave));
  browser.press(-1);
  assert.equal(questions.length, 1);
  assert.equal(browser.location.pathname, "/playbooks/1/edit");
});

test("Back finds what was kept for a page, and a new visit starts without it", () => {
  const browser = fakeBrowser("/calls");
  const app = createHistory(browser);
  app.keep("list", 3);
  app.navigate("/calls/1");
  assert.equal(app.kept("list"), undefined);
  browser.press(-1);
  assert.equal(app.kept("list"), 3);
  app.navigate("/orders");
  app.keep("list", 2);
  browser.press(-1);
  // This takes the place of the orders, which came after it.
  app.navigate("/calls");
  assert.equal(app.kept("list"), undefined);
  browser.press(-1);
  app.navigate("/calls?state=completed", { replace: true });
  assert.equal(app.kept("list"), undefined);
});

test("a reload finds what was kept, here and on the way back, without the names", () => {
  const browser = fakeBrowser("/calls");
  const app = createHistory(browser);
  app.keep("list of Sharma", { page: 3 });
  app.navigate("/orders");
  app.keep("orders", { page: 2 });
  assert.ok(!JSON.stringify(browser.history.state).includes("orders"));

  const reloaded = createHistory(browser);
  assert.deepEqual(reloaded.kept("orders"), { page: 2 });
  browser.press(-1);
  assert.deepEqual(reloaded.kept("list of Sharma"), { page: 3 });
  reloaded.forget("list of Sharma");
  assert.equal(createHistory(browser).kept("list of Sharma"), undefined);
});

test("nothing is kept with the wrong page while somebody is asked whether to leave", () => {
  const { app, browser, where } = openForm();
  app.guard(() => app.keep("draft", 1));
  browser.press(-1);
  assert.deepEqual(where(), ["/playbooks/1/edit", "/playbooks/1/edit"]);
  assert.equal(app.kept("draft"), 1);
});
