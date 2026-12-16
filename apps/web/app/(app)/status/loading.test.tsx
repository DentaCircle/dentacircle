import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";

import StatusLoading from "@/app/(app)/status/loading";

test("announces that status is being checked with the shared skeleton", () => {
  render(<StatusLoading />);
  const status = screen.getByRole("status", { name: "Checking status" });
  expect(status).toHaveTextContent("Checking status…");
  expect(status.querySelector("[aria-hidden='true']")).toHaveClass("motion-safe:animate-pulse");
});
