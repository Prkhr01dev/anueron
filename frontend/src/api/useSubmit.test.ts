import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClientProvider } from "@tanstack/react-query";
import { createElement } from "react";
import { renderToString } from "react-dom/server";
import { createQueryClient } from "./queryClient.ts";
import { useSubmit } from "./useSubmit.ts";

const turn = () => new Promise((resolve) => setTimeout(resolve));

test("what shares a key waits for each other, also from a page that was drawn again", async () => {
  const client = createQueryClient();
  let sent = 0;
  let answer = () => {};
  /** Draws the page once, as it is after coming back to it. */
  function pageFor(id: string): () => void {
    let press = () => {};
    function Page() {
      const { submit } = useSubmit({
        mutationKey: ["change", id],
        send: () => {
          sent += 1;
          return new Promise<void>((resolve) => {
            answer = resolve;
          });
        },
      });
      press = () => submit();
      return null;
    }
    renderToString(createElement(QueryClientProvider, { client }, createElement(Page)));
    return press;
  }

  pageFor("a")();
  await turn();
  pageFor("a")();
  await turn();
  assert.equal(sent, 1);
  answer();
  await turn();
  pageFor("a")();
  pageFor("b")();
  await turn();
  assert.equal(sent, 3);
  client.clear();
});
