import type { ApiResult } from "@/lib/api/errors";
import { isRecord, stringField, stringListField } from "@/lib/api/parse";
import { cookieHeaders, getJson } from "@/lib/api/requests";
import type { components } from "@/lib/api/schema";

export type HealthResponse = components["schemas"]["HealthResponse"];

export type CurrentUser = components["schemas"]["UserResponse"];

export function getHealth(): Promise<ApiResult<HealthResponse>> {
  return getJson("/health", healthData);
}

export function getReadiness(): Promise<ApiResult<HealthResponse>> {
  return getJson("/health/ready", healthData);
}

export function getCurrentUser(cookieHeader: string): Promise<ApiResult<CurrentUser>> {
  return getJson("/auth/me", currentUserData, cookieHeaders(cookieHeader));
}

function healthData(value: unknown): HealthResponse | null {
  if (typeof value !== "object" || value === null || !("status" in value)) return null;
  const status = value.status;
  if (typeof status !== "string") return null;
  const data: HealthResponse = { status };
  return data;
}

function currentUserData(value: unknown): CurrentUser | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const email = stringField(value, "email");
  const fullName = stringField(value, "full_name");
  const roles = stringListField(value, "roles");
  const clinic = isRecord(value.clinic) ? value.clinic : null;
  const clinicId = clinic === null ? null : stringField(clinic, "id");
  const clinicName = clinic === null ? null : stringField(clinic, "name");
  if (id === null || email === null || fullName === null || roles === null || clinicId === null || clinicName === null) {
    return null;
  }
  return {
    id,
    email,
    full_name: fullName,
    roles,
    clinic: { id: clinicId, name: clinicName },
  };
}
