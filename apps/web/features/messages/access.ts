/** Roles that may use the messages inbox and patient conversations. The API checks this again. */

const MESSAGE_ROLES = ["clinician", "receptionist", "clinic_admin"] as const;

export function canUseMessages(roles: readonly string[]): boolean {
  return roles.some((role) => MESSAGE_ROLES.some((allowed) => allowed === role));
}
