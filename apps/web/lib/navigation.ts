import { canBookAppointments } from "@/features/appointments/access";
import { canReadAudit } from "@/features/audit/client";
import { canUseFollowUpQueue } from "@/features/follow-ups/access";
import { canReadInventory } from "@/features/inventory/access";
import { canUseLab } from "@/features/lab/access";
import { canUseMessages } from "@/features/messages/access";
import { canRegisterPatients } from "@/features/patients/access";
import { canUseRecallQueue } from "@/features/recalls/access";
import { canUseReminders } from "@/features/reminders/access";

export type NavItem = {
  href: "/" | "/patients" | "/calendar" | "/follow-ups" | "/recalls" | "/reminders" | "/lab" | "/inventory" | "/status" | "/messages" | "/audit";
  label: string;
};

export const navItems = [
  { href: "/", label: "Dashboard" },
  { href: "/patients", label: "Patients" },
  { href: "/calendar", label: "Calendar" },
  { href: "/follow-ups", label: "Follow-ups" },
  { href: "/recalls", label: "Recalls" },
  { href: "/reminders", label: "Reminders" },
  { href: "/lab", label: "Lab" },
  { href: "/inventory", label: "Inventory" },
  { href: "/messages", label: "Messages" },
  { href: "/audit", label: "Audit log" },
  { href: "/status", label: "Status" },
] as const satisfies readonly NavItem[];

type AccessCheck = (roles: readonly string[]) => boolean;

const everyone: AccessCheck = () => true;

/**
 * The check each nav entry uses. Each one is the same helper its page uses to refuse
 * access, so a hidden entry and a refused page cannot drift apart.
 */
export const navAccess: Record<NavItem["href"], AccessCheck> = {
  "/": everyone,
  "/patients": canRegisterPatients,
  "/calendar": canBookAppointments,
  "/follow-ups": canUseFollowUpQueue,
  "/recalls": canUseRecallQueue,
  "/reminders": canUseReminders,
  "/lab": canUseLab,
  "/inventory": canReadInventory,
  "/messages": canUseMessages,
  "/audit": canReadAudit,
  "/status": everyone,
};

/** The nav entries a user with these roles can open, in the usual order. */
export function navItemsFor(roles: readonly string[]): NavItem[] {
  return navItems.filter((item) => navAccess[item.href](roles));
}

export function isNavCurrent(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}
