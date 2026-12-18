import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import Loading from "@/app/(app)/loading";

test("announces loading with a neutral skeleton that respects reduced motion", () => {
  render(<Loading />);
  const status = screen.getByRole("status", { name: "Loading workspace" });
  expect(status).toHaveTextContent("Loading your clinic workspace…");
  const skeleton = status.querySelector("[aria-hidden='true']");
  expect(skeleton).toHaveClass("motion-safe:animate-pulse");
  // A heading bar and one content block, not a dashboard-shaped grid of cards.
  expect(skeleton?.children).toHaveLength(2);
});
