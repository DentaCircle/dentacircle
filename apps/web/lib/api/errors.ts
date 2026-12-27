export const GENERIC_ERROR_MESSAGE = "The response could not be read.";
export const NETWORK_ERROR_MESSAGE = "The API could not be reached.";
export const TIMEOUT_ERROR_MESSAGE = "The API did not respond in time.";
/** What staff read when a save does not reach the server or gets no answer in time. */
export const UNREACHABLE_MESSAGE = "Could not reach the server.";
export const REQUEST_TIMEOUT_MS = 5_000;

/**
 * For a request that sends a WhatsApp message or waits behind one. The API can make three
 * gateway calls of up to five seconds each before it answers.
 */
export const GATEWAY_TIMEOUT_MS = 20_000;
/** A file of up to 8 MiB needs longer than an ordinary call on a slow link. */
export const UPLOAD_TIMEOUT_MS = 60_000;

export type ApiError =
  | {
      kind: "api";
      status: number;
      code: string;
      message: string;
      requestId: string;
    }
  | { kind: "network"; message: string }
  | { kind: "timeout"; message: string };

export type ApiResult<T> = { ok: true; data: T } | { ok: false; error: ApiError };

type ErrorShape = {
  error: {
    code: string;
    message: string;
    request_id: string;
  };
};

export function genericApiError(status: number): ApiError {
  return {
    kind: "api",
    status,
    code: "invalid_response",
    message: GENERIC_ERROR_MESSAGE,
    requestId: "",
  };
}

export function parseErrorBody(status: number, body: unknown): ApiError {
  if (!isErrorShape(body)) return genericApiError(status);
  return {
    kind: "api",
    status,
    code: body.error.code,
    message: body.error.message,
    requestId: body.error.request_id,
  };
}

function isErrorShape(body: unknown): body is ErrorShape {
  if (typeof body !== "object" || body === null || !("error" in body)) return false;
  const error = body.error;
  if (typeof error !== "object" || error === null) return false;
  if (!("code" in error) || !("message" in error) || !("request_id" in error)) return false;
  return (
    typeof error.code === "string" &&
    typeof error.message === "string" &&
    typeof error.request_id === "string"
  );
}

/** Reads the message of a 422, which the API writes as "body.name: missing; body.unit: too_long". */
export function validationErrors(message: string): { location: string; code: string }[] {
  const errors: { location: string; code: string }[] = [];
  for (const part of message.split("; ")) {
    const [location, code] = part.split(": ");
    if (location !== undefined && code !== undefined) errors.push({ location, code });
  }
  return errors;
}

export function isTimeoutError(error: unknown): boolean {
  return error instanceof DOMException && (error.name === "TimeoutError" || error.name === "AbortError");
}

export function isForbidden(error: ApiError): boolean {
  return error.kind === "api" && error.status === 403;
}

export function isNotFound(error: ApiError): boolean {
  return error.kind === "api" && error.status === 404;
}
