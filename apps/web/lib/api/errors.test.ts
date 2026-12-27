import { expect, test } from "vitest";

import { validationErrors } from "@/lib/api/errors";

test("a 422 message is read as a list of locations and codes, in order", () => {
  expect(validationErrors("body.name: missing; body.unit: string_too_long")).toEqual([
    { location: "body.name", code: "missing" },
    { location: "body.unit", code: "string_too_long" },
  ]);
});

test("a message without a location and code gives nothing", () => {
  expect(validationErrors("The request is not valid.")).toEqual([]);
  expect(validationErrors("")).toEqual([]);
});
