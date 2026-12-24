import { describe, expect, test } from "vitest";

import { canBookAppointments } from "@/features/appointments/access";
import { canReadAudit } from "@/features/audit/client";
import { canUseFollowUpQueue } from "@/features/follow-ups/access";
import { canReadInventory } from "@/features/inventory/access";
import { canUseLab } from "@/features/lab/access";
import { canUseMessages } from "@/features/messages/access";
import { canRegisterPatients } from "@/features/patients/access";
import { canUseRecallQueue } from "@/features/recalls/access";
import { canUseReminders } from "@/features/reminders/access";
import { navAccess, navItemsFor } from "@/lib/navigation";

const labels = (roles: readonly string[]) => navItemsFor(roles).map((item) => item.label);

const CARE_TEAM = ["Dashboard", "Patients", "Calendar", "Follow-ups", "Recalls", "Reminders", "Lab"];

describe("navItemsFor", () => {
  test("clinic_admin sees every entry, including the audit log", () => {
    expect(labels(["clinic_admin"])).toEqual([
      ...CARE_TEAM, "Inventory", "Messages", "Audit log", "Status",
    ]);
  });

  test("clinician sees every entry but the audit log", () => {
    expect(labels(["clinician"])).toEqual([...CARE_TEAM, "Inventory", "Messages", "Status"]);
  });

  test("receptionist does not see Inventory", () => {
    expect(labels(["receptionist"])).toEqual([...CARE_TEAM, "Messages", "Status"]);
  });

  test("inventory_admin sees only Dashboard, Inventory and Status", () => {
    expect(labels(["inventory_admin"])).toEqual(["Dashboard", "Inventory", "Status"]);
  });

  test("a user with two roles sees the union in the usual order", () => {
    expect(labels(["inventory_admin", "receptionist"])).toEqual([
      ...CARE_TEAM, "Inventory", "Messages", "Status",
    ]);
  });

  test("a user with no known role sees only Dashboard and Status", () => {
    expect(labels([])).toEqual(["Dashboard", "Status"]);
  });
});

test("each gated nav entry uses the same helper its page uses to refuse access", () => {
  expect(navAccess["/patients"]).toBe(canRegisterPatients);
  expect(navAccess["/calendar"]).toBe(canBookAppointments);
  expect(navAccess["/follow-ups"]).toBe(canUseFollowUpQueue);
  expect(navAccess["/recalls"]).toBe(canUseRecallQueue);
  expect(navAccess["/reminders"]).toBe(canUseReminders);
  expect(navAccess["/lab"]).toBe(canUseLab);
  expect(navAccess["/inventory"]).toBe(canReadInventory);
  expect(navAccess["/messages"]).toBe(canUseMessages);
  expect(navAccess["/audit"]).toBe(canReadAudit);
});

test("only clinic_admin sees the audit log entry", () => {
  for (const role of ["clinician", "receptionist", "inventory_admin"]) {
    expect(labels([role])).not.toContain("Audit log");
  }
  const audit = navItemsFor(["clinic_admin"]).find((item) => item.label === "Audit log");
  expect(audit?.href).toBe("/audit");
});
