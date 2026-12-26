import { errorFrom, noAnswer } from "./errors.ts";
import type { components, paths } from "./schema.ts";

export type Schemas = components["schemas"];
export type Role = Schemas["Role"];
export type User = Schemas["CurrentUser"];

type Method = "get" | "post" | "put" | "patch" | "delete";

type PathWith<M extends Method> = {
  [P in keyof paths]: paths[P] extends Record<M, { responses: unknown }> ? P : never;
}[keyof paths];

type Operation<M extends Method, P extends keyof paths> =
  paths[P] extends Record<M, infer Found> ? Found : never;

type Json<T> = T extends { content: { "application/json": infer Body } } ? Body : undefined;

type Answer<O> = O extends { responses: infer R } ? Json<R[keyof R & (200 | 201 | 204)]> : never;

type PathInput<O> = O extends { parameters: { path: infer Path } }
  ? { path: Path }
  : { path?: undefined };
type QueryInput<O> = O extends { parameters: { query?: infer Query } } ? { query?: Query } : never;
/** The schema describes JSON bodies only. The one other kind is an uploaded file. */
type BodyInput<O> = O extends { requestBody: { content: { "application/json": infer Body } } }
  ? { body: Body }
  : { body?: Blob };

type Input<O> = PathInput<O> & QueryInput<O> & BodyInput<O> & Options;

interface Options {
  signal?: AbortSignal;
  /** For a request that is not a GET but changes nothing, so its errors need no warning. */
  savesNothing?: boolean;
}

type InputArgument<O> = object extends Input<O> ? [input?: Input<O>] : [input: Input<O>];

/** Calls one endpoint. Path, input and answer are all checked against the generated schema. */
export async function api<M extends Method, P extends PathWith<M>>(
  method: M,
  path: P,
  ...[input]: InputArgument<Operation<M, P>>
): Promise<Answer<Operation<M, P>>> {
  return (await send(method, path, (input ?? {}) as AnyInput)) as Answer<Operation<M, P>>;
}

export interface AnyInput extends Options {
  path?: object | undefined;
  query?: object | undefined;
  body?: unknown;
}

/** `api` without the types, for an endpoint that the schema does not describe yet. */
export async function send(method: Method, path: string, input: AnyInput): Promise<unknown> {
  const request: RequestInit = { method: method.toUpperCase() };
  if (input.signal) request.signal = input.signal;
  if (input.body instanceof Blob) {
    request.body = input.body;
  } else if (input.body !== undefined) {
    request.body = JSON.stringify(input.body);
    request.headers = { "Content-Type": "application/json" };
  }
  // A preview or a read file is sent with POST only because of its size. It saves nothing.
  const isChange = method !== "get" && !input.savesNothing && !path.endsWith("/preview");
  const response = await fetch(urlOf(path, input), request).catch((cause: unknown) => {
    if (input.signal?.aborted) throw cause;
    throw noAnswer(isChange);
  });
  if (response.status === 204) return undefined;
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok || body === null) throw errorFrom(response.status, body, isChange);
  return body;
}

export function urlOf(path: string, input: Pick<AnyInput, "path" | "query">): string {
  const values = new Map<string, unknown>(Object.entries(input.path ?? {}));
  const filled = path.replace(/\{(\w+)\}/g, (_, name: string) =>
    encodeURIComponent(String(values.get(name))),
  );
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries(input.query ?? {})) {
    // A list repeats its name, as in `?id=1&id=2`.
    for (const each of Array.isArray(value) ? value : [value]) {
      if (each !== undefined && each !== null) query.append(name, String(each));
    }
  }
  return query.size ? `${filled}?${query.toString()}` : filled;
}
