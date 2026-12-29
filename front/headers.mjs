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
      ([name]) => !NOT_PASSED.has(name) && !/^(x-forwarded-|cloudfront-|x-amz)/.test(name),
    ),
  );
}

/** Says that a body follows, where the visitor said so. Node adds this by itself only for some methods. */
export function framing(headers) {
  return "transfer-encoding" in headers ? { "transfer-encoding": "chunked" } : {};
}

/**
 * Amazon's edge writes this header itself, with a port at the end, and replaces one that a visitor
 * sent (tried on 26 Dec 2026). `x-forwarded-for` is no use: a visitor can write its start, and it
 * ends with addresses inside Amazon that all visitors share.
 */
export function visitorOf(headers) {
  return String(headers["cloudfront-viewer-address"] ?? "").replace(/:\d+$/, "");
}
