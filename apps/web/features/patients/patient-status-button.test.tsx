import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { PatientStatusButton } from "@/features/patients/patient-status-button";
import { GATEWAY_TIMEOUT_MS } from "@/lib/api/errors";
import { hangingFetch, passTime } from "@/lib/test/hanging-fetch";

const refresh = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), refresh }),
}));

beforeEach(() => vi.useFakeTimers());

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  refresh.mockReset();
});

test("a timeout clears pending, shows the fixed copy, and only a deliberate retry sends again", async () => {
  const fetchMock = hangingFetch();
  vi.stubGlobal("fetch", fetchMock);
  render(<PatientStatusButton patientId="patient-1" status="active" />);
  const button = screen.getByRole("button", { name: "Mark inactive" });

  fireEvent.click(button);
  expect(fetchMock).toHaveBeenCalledTimes(1);
  expect(button).toBeDisabled();

  await passTime(GATEWAY_TIMEOUT_MS - 1);
  expect(button).toBeDisabled();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();

  await passTime(1);
  expect(screen.getByRole("alert")).toHaveTextContent("Could not reach the server.");
  expect(button).toBeEnabled();
  expect(screen.getByText("Active")).toBeInTheDocument();
  expect(refresh).not.toHaveBeenCalled();

  await passTime(10 * GATEWAY_TIMEOUT_MS);
  expect(fetchMock).toHaveBeenCalledTimes(1);

  fireEvent.click(button);
  expect(fetchMock).toHaveBeenCalledTimes(2);
});

test("a dropped request shows the same fixed copy", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("failed")));
  render(<PatientStatusButton patientId="patient-1" status="active" />);
  fireEvent.click(screen.getByRole("button", { name: "Mark inactive" }));
  await passTime(0);
  expect(screen.getByRole("alert")).toHaveTextContent("Could not reach the server.");
  expect(screen.getByRole("button", { name: "Mark inactive" })).toBeEnabled();
});
