import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { Inbox } from "@/features/messages/inbox";
import { REQUEST_TIMEOUT_MS } from "@/lib/api/errors";
import { hangingFetch, passTime } from "@/lib/test/hanging-fetch";

afterEach(() => vi.unstubAllGlobals());

test("shows the latest message and refreshes", async () => {
  const fetcher = vi.fn(async (input: RequestInfo | URL) => String(input).includes("connection")
    ? Response.json({status: "connected", can_send_text: true})
    : Response.json({items: [{patient: {id: "p1", display_id: "P-0001", full_name: "Synthetic Person", status: "active"}, latest_message: {origin: "provider", state: "received", body: "<b>literal</b>", created_at: "2026-01-01T00:00:00Z"}, message_count: 1}], total: 1, page: 1, page_size: 20}));
  vi.stubGlobal("fetch", fetcher);
  render(<Inbox timezone="Asia/Kolkata" />);
  expect(await screen.findByText("<b>literal</b>")).toBeInTheDocument();
  expect(screen.getByRole("link", {name: /Synthetic Person/})).toHaveAttribute("href", "/patients/p1/messages");
  await userEvent.click(screen.getByRole("button", {name: "Refresh"}));
  expect(fetcher).toHaveBeenCalledTimes(4);
});

test("reports a refused inbox", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response(null, {status: 403})));
  render(<Inbox timezone="Asia/Kolkata" />);
  expect(await screen.findByRole("alert")).toHaveTextContent("You do not have access to messages.");
});

test("a timed-out load shows the fixed copy, does not load again by itself, and Refresh loads once more", async () => {
  vi.useFakeTimers();
  try {
    const fetcher = hangingFetch();
    vi.stubGlobal("fetch", fetcher);
    render(<Inbox timezone="Asia/Kolkata" />);
    await passTime(0);
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(screen.getByText("Loading messages…")).toBeInTheDocument();

    await passTime(REQUEST_TIMEOUT_MS - 1);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    await passTime(1);
    expect(screen.getByRole("alert")).toHaveTextContent("Messages could not be loaded.");

    await passTime(10 * REQUEST_TIMEOUT_MS);
    expect(fetcher).toHaveBeenCalledTimes(2);

    fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
    await passTime(0);
    expect(fetcher).toHaveBeenCalledTimes(4);
  } finally {
    vi.useRealTimers();
  }
});

test("a hung connection check leaves the inbox readable", async () => {
  vi.useFakeTimers();
  try {
    const hanging = hangingFetch();
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => String(input).includes("connection")
      ? hanging(input, init)
      : Response.json({ items: [], total: 0, page: 1, page_size: 20 })));
    render(<Inbox timezone="Asia/Kolkata" />);
    await passTime(REQUEST_TIMEOUT_MS);
    expect(screen.getByText("No conversations yet.")).toBeInTheDocument();
    expect(screen.getByText(/Connection: disconnected/)).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  } finally {
    vi.useRealTimers();
  }
});

test("a slow answer for an earlier page does not replace the page on screen", async () => {
  const answers = new Map<number, (response: Response) => void>();
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.includes("connection")) {
      return Promise.resolve(Response.json({ status: "connected", can_send_text: true }));
    }
    const page = Number(new URL(url, "http://localhost").searchParams.get("page"));
    if (page === 1) return Promise.resolve(Response.json(inboxPage(1)));
    return new Promise<Response>((resolve) => { answers.set(page, resolve); });
  }));
  render(<Inbox timezone="Asia/Kolkata" />);
  await screen.findByText("Message on page 1");

  await userEvent.click(screen.getByRole("button", { name: "Next" }));
  await userEvent.click(screen.getByRole("button", { name: "Next" }));
  answers.get(3)?.(Response.json(inboxPage(3)));
  await screen.findByText("Message on page 3");
  answers.get(2)?.(Response.json(inboxPage(2)));
  // Let the late answer be read before checking that it changed nothing.
  await act(() => new Promise((resolve) => setTimeout(resolve, 20)));

  expect(screen.getByText("Page 3")).toBeInTheDocument();
  expect(screen.getByText("Message on page 3")).toBeInTheDocument();
  expect(screen.queryByText("Message on page 2")).not.toBeInTheDocument();
});

function inboxPage(page: number) {
  return {
    items: [{
      patient: { id: `p${page}`, display_id: `P-000${page}`, full_name: "Synthetic Person", status: "active" },
      latest_message: { origin: "provider", state: "received", body: `Message on page ${page}`, created_at: "2026-01-01T00:00:00Z" },
      message_count: 1,
    }],
    total: 60,
    page,
    page_size: 20,
  };
}
