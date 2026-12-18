import { expect, test } from "vitest";

import { canUseMessages } from "@/features/messages/access";

test("care team roles may use messages", () => {
  expect(canUseMessages(["clinic_admin"])).toBe(true);
  expect(canUseMessages(["clinician"])).toBe(true);
  expect(canUseMessages(["receptionist"])).toBe(true);
});

test("inventory_admin and no role may not use messages", () => {
  expect(canUseMessages(["inventory_admin"])).toBe(false);
  expect(canUseMessages([])).toBe(false);
});
