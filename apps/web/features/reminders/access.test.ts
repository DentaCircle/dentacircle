import { expect, test } from "vitest";

import { canUseReminders } from "@/features/reminders/access";

test("care team roles may use reminders", () => {
  expect(canUseReminders(["clinic_admin"])).toBe(true);
  expect(canUseReminders(["clinician"])).toBe(true);
  expect(canUseReminders(["receptionist"])).toBe(true);
});

test("inventory_admin and no role may not use reminders", () => {
  expect(canUseReminders(["inventory_admin"])).toBe(false);
  expect(canUseReminders([])).toBe(false);
});
