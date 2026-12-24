import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";

import { PatientSearchForm } from "@/features/patients/patient-search-form";

test("the patient search input matches the API search limit", () => {
  render(<PatientSearchForm query="" statusFilter="all" />);
  expect(screen.getByLabelText("Search")).toHaveAttribute("maxLength", "200");
});
