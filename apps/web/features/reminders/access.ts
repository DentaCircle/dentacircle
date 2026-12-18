/** Roles that may use the reminder queue. The API checks this again. */

const REMINDER_ROLES = ["receptionist", "clinician", "clinic_admin"] as const;

export function canUseReminders(roles: readonly string[]): boolean {
  return roles.some((role) => REMINDER_ROLES.some((allowed) => allowed === role));
}
