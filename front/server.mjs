// Gives the app a clean address on AWS Amplify. It passes every request on to our own server and
// keeps nothing. Live calls cannot come this way: the page opens those at the server itself.
import { createServer } from "node:http";
import { request as send } from "node:https";

const { SERVER_HOST, FRONT_SECRET, HOST = "127.0.0.1", PORT = "3000" } = process.env;
if (!/^[a-z0-9.-]+$/.test(SERVER_HOST ?? "") || (FRONT_SECRET ?? "").length < 32) {
  throw new Error("Set SERVER_HOST, and FRONT_SECRET with at least 32 characters.");
}

const TIMEOUT_MS = 55_000;
// Between two neighbours only (RFC 9110, 7.6.1), or ours to set.
const NOT_PASSED = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
  "host",
  "forwarded",
  "via",
  "x-real-ip",
  "x-front-secret",
  "x-visitor-address",
]);

export function passed(headers) {
  return Object.fromEntries(
    Object.entries(headers).filter(
      ([name]) => !NOT_PASSED.has(name) && !name.startsWith("x-forwarded-"),
    ),
  );
}

/** The last address is the one that Amazon's edge saw. A visitor can write the ones before it. */
export function visitorOf(headers) {
  return String(headers["x-forwarded-for"] ?? "").split(",").at(-1).trim();
}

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
