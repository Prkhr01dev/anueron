// What may pass between a visitor and our server.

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
