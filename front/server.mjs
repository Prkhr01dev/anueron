// Gives the app a clean address on AWS Amplify. It passes every request on to our own server and
// keeps nothing. Live calls cannot come this way: the page opens those at the server itself.
import { createServer } from "node:http";
import { request as send } from "node:https";
import { framing, passed, visitorOf } from "./headers.mjs";

const { SERVER_HOST, FRONT_SECRET, HOST = "127.0.0.1", PORT = "3000" } = process.env;
if (!/^[a-z0-9.-]+$/.test(SERVER_HOST ?? "") || (FRONT_SECRET ?? "").length < 32) {
  throw new Error("Set SERVER_HOST, and FRONT_SECRET with at least 32 characters.");
}

const TIMEOUT_MS = 55_000;
createServer((visit, answer) => {
  const failed = () => {
    if (answer.headersSent) return answer.destroy();
    const error = { code: "unreachable", message: "The app does not answer. Try again in a minute." };
    answer.writeHead(502, { "content-type": "application/json", "cache-control": "no-store" });
    answer.end(JSON.stringify({ error: { ...error, request_id: "" } }));
  };
  const onward = send(
    {
      host: SERVER_HOST,
      method: visit.method,
      path: visit.url,
      timeout: TIMEOUT_MS,
      headers: {
        ...passed(visit.headers),
        ...framing(visit.headers),
        "x-front-secret": FRONT_SECRET,
        "x-visitor-address": visitorOf(visit.headers),
      },
    },
    (reply) => {
      const headers = passed(reply.headers);
      // The edge may keep only what the server says is the same for everyone.
      if (!/\bpublic\b/.test(headers["cache-control"] ?? "")) headers["cache-control"] = "no-store";
      answer.writeHead(reply.statusCode ?? 502, headers);
      reply.pipe(answer);
      reply.on("error", failed);
    },
  );
  onward.on("timeout", () => onward.destroy());
  onward.on("error", failed);
  answer.on("close", () => onward.destroy());
  visit.pipe(onward);
}).listen(Number(PORT), HOST);
