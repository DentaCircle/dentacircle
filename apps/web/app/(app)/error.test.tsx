import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";

import WorkspaceError from "@/app/(app)/error";

const refresh = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), refresh }),
}));

afterEach(() => refresh.mockReset());

test("shows fixed copy and never the error message or digest", () => {
  const error = Object.assign(new Error("synthetic-marker-raw-body"), { digest: "synthetic-digest-marker" });
  render(<WorkspaceError error={error} reset={vi.fn()} />);

  expect(screen.getByRole("heading", { name: "Something went wrong" })).toBeInTheDocument();
  expect(screen.getByText("This page could not be shown. The rest of the workspace still works.")).toBeInTheDocument();
  expect(document.body).not.toHaveTextContent("synthetic-marker-raw-body");
  expect(document.body).not.toHaveTextContent("synthetic-digest-marker");
});

test("try again refreshes the server components and resets the boundary once each", async () => {
  const user = userEvent.setup();
  const reset = vi.fn();
  render(<WorkspaceError error={new Error("synthetic-marker")} reset={reset} />);

  await user.click(screen.getByRole("button", { name: "Try again" }));

  expect(refresh).toHaveBeenCalledOnce();
  expect(reset).toHaveBeenCalledOnce();
  expect(refresh.mock.invocationCallOrder[0]).toBeLessThan(reset.mock.invocationCallOrder[0]);
});
