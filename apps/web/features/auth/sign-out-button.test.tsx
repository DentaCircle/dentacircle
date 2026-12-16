import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";

import { SignOutButton } from "@/features/auth/sign-out-button";
import { REQUEST_TIMEOUT_MS } from "@/lib/api/errors";
import { hangingFetch, passTime } from "@/lib/test/hanging-fetch";

const push = vi.hoisted(() => vi.fn());
const refresh = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push, refresh }),
}));

afterEach(() => {
  push.mockReset();
  refresh.mockReset();
  vi.unstubAllGlobals();
});

test("posts logout and goes to the login page", async () => {
  const user = userEvent.setup();
  const fetchMock = vi.fn(() => Promise.resolve({ ok: true, status: 204 }));
  vi.stubGlobal("fetch", fetchMock);
  render(<SignOutButton />);

  await user.click(screen.getByRole("button", { name: "Sign out" }));

  expect(fetchMock).toHaveBeenCalledWith("/api/auth/logout", {
    method: "POST",
    credentials: "same-origin",
    signal: expect.any(AbortSignal),
  });
  expect(push).toHaveBeenCalledWith("/login");
  expect(refresh).toHaveBeenCalledOnce();
});

test("a timeout clears pending without leaving, and only a deliberate retry sends again", async () => {
  vi.useFakeTimers();
  try {
    const fetchMock = hangingFetch();
    vi.stubGlobal("fetch", fetchMock);
    render(<SignOutButton />);
    const button = screen.getByRole("button", { name: "Sign out" });

    fireEvent.click(button);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(button).toBeDisabled();
    await passTime(REQUEST_TIMEOUT_MS - 1);
    expect(button).toBeDisabled();

    await passTime(1);
    expect(button).toBeEnabled();
    expect(push).not.toHaveBeenCalled();
    await passTime(10 * REQUEST_TIMEOUT_MS);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    fireEvent.click(button);
    expect(fetchMock).toHaveBeenCalledTimes(2);
  } finally {
    vi.useRealTimers();
  }
});
