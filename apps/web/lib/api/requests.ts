import {
  type ApiResult,
  genericApiError,
  isTimeoutError,
  NETWORK_ERROR_MESSAGE,
  parseErrorBody,
  TIMEOUT_ERROR_MESSAGE,
} from "@/lib/api/errors";
import { fetchWithTimeout, readJson } from "@/lib/api/transport";

const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";

export function apiBaseUrl(): string {
  const configured = process.env.API_BASE_URL;
  if (configured === undefined || configured.trim() === "") return DEFAULT_API_BASE_URL;
  return configured.replace(/\/$/, "");
}

export function cookieHeaders(cookieHeader: string): HeadersInit | undefined {
  if (cookieHeader === "") return undefined;
  return { cookie: cookieHeader };
}

export async function getJsonFromBrowser<T>(
  path: string,
  parse: (value: unknown) => T | null,
): Promise<ApiResult<T>> {
  try {
    const response = await fetchWithTimeout(path, { credentials: "same-origin" });
    if (!response.ok) {
      return { ok: false, error: parseErrorBody(response.status, await readJson(response)) };
    }
    const data = parse(await readJson(response));
    if (data === null) return { ok: false, error: genericApiError(response.status) };
    return { ok: true, data };
  } catch (error) {
    return requestFailure(error);
  }
}

export async function getJson<T>(
  path: string,
  parse: (value: unknown) => T | null,
  headers?: HeadersInit,
): Promise<ApiResult<T>> {
  try {
    const response = await fetchWithTimeout(`${apiBaseUrl()}${path}`, {
      cache: "no-store",
      headers,
    });
    if (!response.ok) {
      const body: unknown = await readJson(response);
      return { ok: false, error: parseErrorBody(response.status, body) };
    }
    const data = parse(await readJson(response));
    if (data === null) return { ok: false, error: genericApiError(response.status) };
    return { ok: true, data };
  } catch (error) {
    return requestFailure(error);
  }
}

export function sendEmpty(method: "POST", path: string): Promise<ApiResult<null>> {
  return sendRequest(path, { method });
}

export function sendJson(
  method: "POST" | "PATCH" | "PUT",
  path: string,
  body: unknown,
): Promise<ApiResult<null>> {
  return sendRequest(path, {
    method,
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
}

export async function sendRequest(
  path: string,
  init: RequestInit,
  timeoutMs?: number,
): Promise<ApiResult<null>> {
  try {
    const response = await fetchWithTimeout(
      path,
      { ...init, credentials: "same-origin" },
      undefined,
      timeoutMs,
    );
    if (!response.ok) {
      return { ok: false, error: parseErrorBody(response.status, await readJson(response)) };
    }
    return { ok: true, data: null };
  } catch (error) {
    return requestFailure(error);
  }
}

function requestFailure(error: unknown): ApiResult<never> {
  if (isTimeoutError(error)) {
    return { ok: false, error: { kind: "timeout", message: TIMEOUT_ERROR_MESSAGE } };
  }
  return { ok: false, error: { kind: "network", message: NETWORK_ERROR_MESSAGE } };
}
