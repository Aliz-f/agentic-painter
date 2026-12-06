// Same-origin JSON transport. No retries, redirects, provider calls or secret input.
export type ApiFailure = "input" | "conflict" | "configuration" | "not-found" |
  "rejected" | "server" | "network" | "protocol" | "aborted";

export class ApiError extends Error {
  readonly kind: ApiFailure;
  readonly status: number | null;
  readonly uncertainStart: boolean;
  constructor(kind: ApiFailure, message: string, status: number | null = null, uncertainStart = false) {
    super(message);
    this.name = "ApiError";
    this.kind = kind;
    this.status = status;
    this.uncertainStart = uncertainStart;
  }
}

export function executionConfigError(value:unknown):value is string {
  return typeof value==="string" && (/^Invalid [A-Z_]{1,60}; check the documented bounds\.$/.test(value)||/^Set (LEHMUS_API_KEY|MODEL_ID|API_BASE) in the root \.env or environment\.$/.test(value));
}
export function protocolError(): ApiError {
  return new ApiError("protocol", "The backend returned an unexpected response.");
}

type Fetcher = typeof fetch;
type Decoder<T> = (value: unknown) => T;
type Options = { signal?: AbortSignal; body?: { subject: string }; cancel?: boolean };

async function httpError(response: Response, start: boolean): Promise<ApiError> {
  const s = response.status;
  if (s === 409) return new ApiError("conflict", start ? "A run is already active. Refresh history before starting again." : "The requested resource is not ready or changed. Refresh and retry.", s);
  if (s === 422 || s === 415) return new ApiError("input", "The backend rejected the request. Check the painting subject or request parameters.", s);
  if (s === 404 && !start) return new ApiError("not-found", "The requested run was not found.", s);
  if (s === 400 || s === 403) return new ApiError("rejected", "Local request rejected. Check the local server and proxy configuration.", s);
  if (s === 503 && response.headers.get("content-type")?.toLowerCase().includes("application/json")) {
    try {
      const body: unknown = await response.json();
      if (typeof body === "object" && body !== null && "detail" in body &&
          (body.detail === "Model configuration is unavailable." || executionConfigError(body.detail))) {
        return new ApiError("configuration", executionConfigError(body.detail)?`${body.detail} Recreate or restart the backend.`:"Model configuration is missing. Configure and restart the local backend; history remains readable.", s);
      }
    } catch { /* An unknown/proxy 503 cannot establish the outcome of POST. */ }
  }
  return new ApiError("server", "The local backend could not complete the request.", s, start);
}

export function createApiClient(fetcher: Fetcher = fetch, timeoutMs = 15000) {
  async function request<T>(path: string, expected: 200 | 202, accept: string, read: (response: Response) => Promise<T>, options: Options = {}): Promise<T> {
    const start = options.body !== undefined;
    if (!path.startsWith("/api/") || path.startsWith("//")) throw protocolError();
    const controller = new AbortController();
    const cancel = () => controller.abort();
    options.signal?.addEventListener("abort", cancel, { once: true });
    if (options.signal?.aborted) controller.abort();
    const timer = setTimeout(cancel, timeoutMs);
    const cancellationError = () => new ApiError(options.signal?.aborted ? "aborted" : "network",
      options.signal?.aborted ? "Request canceled." : "Local request timed out.", null, start);
    try {
      if (controller.signal.aborted) throw cancellationError();
      const response = await fetcher(path, {
        method: start || options.cancel ? "POST" : "GET",
        headers: start ? { Accept: accept, "Content-Type": "application/json" } : { Accept: accept },
        ...(start ? { body: JSON.stringify(options.body) } : {}),
        credentials: "same-origin", cache: "no-store", redirect: "error", signal: controller.signal,
      });
      if (controller.signal.aborted) throw cancellationError();
      if (!response.ok) {
        const failure=await httpError(response,start);
        if(controller.signal.aborted)throw cancellationError();
        throw failure;
      }
      if (response.status !== expected || response.headers.get("content-type")?.split(";")[0].trim().toLowerCase() !== accept) throw protocolError();
      let value: T;
      try { value = await read(response); }
      catch (error) {
        if (controller.signal.aborted) throw error;
        throw protocolError();
      }
      if (controller.signal.aborted) throw cancellationError();
      return value;
    } catch (error) {
      if (error instanceof ApiError) {
        // A bad success body, timeout or transport failure after POST may hide a reservation.
        if (start && (error.kind === "protocol" || error.kind === "aborted")) {
          throw new ApiError(error.kind, error.message, error.status, true);
        }
        throw error;
      }
      if (controller.signal.aborted) {
        throw cancellationError();
      }
      throw new ApiError("network", "Unable to complete the local backend request.", null, start);
    } finally {
      clearTimeout(timer);
      options.signal?.removeEventListener("abort", cancel);
    }
  }
  function json<T>(path: string, expected: 200 | 202, decode: Decoder<T>, options: Options = {}) {
    return request(path, expected, "application/json", async response => decode(await response.json()), options);
  }
  function png(path: string, signal?: AbortSignal) {
    return request(path, 200, "image/png", response => response.arrayBuffer(), { signal });
  }
  function zip(path: string, signal?: AbortSignal) {
    return request(path, 200, "application/zip", response => response.arrayBuffer(), { signal });
  }
  return { json, png, zip };
}
