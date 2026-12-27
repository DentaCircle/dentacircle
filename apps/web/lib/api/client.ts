/** The one import path for API calls. Each area of the app has its own file beside this one. */
export type { ApiError, ApiResult } from "@/lib/api/errors";
export * from "@/lib/api/session";
export * from "@/lib/api/patients";
export { apiBaseUrl } from "@/lib/api/requests";
export * from "@/lib/api/appointments";
export * from "@/lib/api/reminders";
export * from "@/lib/api/care";
export * from "@/lib/api/follow-ups";
export * from "@/lib/api/recalls";
export * from "@/lib/api/timeline";
export * from "@/lib/api/documents";
export type { LabWorkStatus } from "@/lib/api/parse";
export * from "@/lib/api/lab-work";
export * from "@/lib/api/inventory";
