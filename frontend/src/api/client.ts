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
/** The schema describes JSON bodies only. The one other kind is a CSV file. */
type BodyInput<O> = O extends { requestBody: { content: { "application/json": infer Body } } }
  ? { body: Body }
  : { body?: Blob };

type Input<O> = PathInput<O> & QueryInput<O> & BodyInput<O> & { signal?: AbortSignal };
type InputArgument<O> = object extends Input<O> ? [input?: Input<O>] : [input: Input<O>];

/** Calls one endpoint. Path, input and answer are all checked against the generated schema. */
export async function api<M extends Method, P extends PathWith<M>>(
  method: M,
  path: P,
  ...[input]: InputArgument<Operation<M, P>>
): Promise<Answer<Operation<M, P>>> {
  return (await send(method, path, (input ?? {}) as AnyInput)) as Answer<Operation<M, P>>;
}

interface AnyInput {
  path?: object | undefined;
  query?: object | undefined;
  body?: unknown;
  signal?: AbortSignal;
}

async function send(method: Method, path: string, input: AnyInput): Promise<unknown> {
  const request: RequestInit = { method: method.toUpperCase() };
  if (input.signal) request.signal = input.signal;
  if (input.body instanceof Blob) {
    request.body = input.body;
  } else if (input.body !== undefined) {
    request.body = JSON.stringify(input.body);
    request.headers = { "Content-Type": "application/json" };
  }
  const isChange = method !== "get";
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
    if (value !== undefined && value !== null) query.set(name, String(value));
  }
  return query.size ? `${filled}?${query.toString()}` : filled;
}
