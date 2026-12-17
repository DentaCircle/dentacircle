import type { AuditItem } from "@/features/audit/client";

// The same record types and actions the API accepts (domain/audit.py).
export const RECORD_TYPES: ReadonlyArray<readonly [string, string]> = [
  ["patient", "Patient"],
  ["appointment", "Appointment"],
  ["care_plan", "Care plan"],
  ["care_item", "Care item"],
  ["care_session", "Care session"],
  ["follow_up", "Follow-up"],
  ["recall", "Recall"],
  ["document", "Document"],
  ["lab_work", "Lab work"],
  ["inventory_item", "Inventory item"],
  ["inventory_category", "Inventory category"],
  ["inventory_batch", "Inventory batch"],
  ["inventory_transaction", "Inventory transaction"],
  ["procedure_resource_rule", "Resource rule"],
  ["reminder", "Reminder"],
  ["message", "Message"],
  ["messaging_contact", "Messaging contact"],
];

export const ACTIONS: ReadonlyArray<readonly [string, string]> = [
  ["create", "Created"],
  ["update", "Updated"],
  ["status_change", "Status changed"],
  ["delete", "Deleted"],
];

const RECORD_LABELS = new Map(RECORD_TYPES);
const ACTION_LABELS = new Map(ACTIONS);

export function recordLabel(type: string): string {
  return RECORD_LABELS.get(type) ?? type;
}

export function actionLabel(action: string): string {
  return ACTION_LABELS.get(action) ?? action;
}

export function actorLabel(actor: AuditItem["actor"]): string {
  return actor.kind === "staff" ? actor.name : "WhatsApp (patient message)";
}

export function shortId(id: string): string {
  return id.slice(0, 8);
}

export function fieldsLabel(fields: readonly string[]): string {
  return fields.length === 0 ? "—" : fields.map((field) => field.replaceAll("_", " ")).join(", ");
}

export function clinicTime(instant: string, timeZone: string): string {
  return new Intl.DateTimeFormat("en-IN", {
    timeZone,
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(new Date(instant));
}
