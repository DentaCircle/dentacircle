import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, test, vi } from "vitest";

import { ContactedButton as FollowUpContactedButton } from "@/features/follow-ups/contacted-button";
import { ContactedButton as RecallContactedButton } from "@/features/recalls/contacted-button";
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
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

// The id needs encoding, so the test proves the button encodes it.
const ID = "row 1/2";
const ENCODED = "row%201%2F2";

type View = "due" | "all";

const BUTTONS = [
  {
    name: "follow-up",
    endpoint: `/api/follow-ups/${ENCODED}/contacted`,
    queue: "/follow-ups",
    render: (view: View, page: number) =>
      render(<FollowUpContactedButton followUpId={ID} view={view} page={page} />),
  },
  {
    name: "recall",
    endpoint: `/api/recalls/${ENCODED}/contacted`,
    queue: "/recalls",
    render: (view: View, page: number) =>
      render(<RecallContactedButton recallId={ID} view={view} page={page} />),
  },
];

function errorBody(code: string, message = "synthetic-raw-message <b>hostile</b>") {
  return { error: { code, message, request_id: "req-1" } };
}

function respond(status: number, body?: unknown): Response {
  if (body === undefined) return new Response(null, { status });
  if (typeof body === "string") return new Response(body, { status });
  return Response.json(body, { status });
}

function stubFetch(...responses: Response[]) {
  const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>();
  for (const response of responses) fetchMock.mockResolvedValueOnce(response);
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function button() {
  return screen.getByRole("button", { name: "Mark contacted" });
}

describe.each(BUTTONS)("$name contacted button", (target) => {
  // Criterion 1: endpoint compatibility.
  test.each([
    { view: "due" as const, page: 1, query: "page=1" },
    { view: "all" as const, page: 3, query: "view=all&page=3" },
  ])("posts once with no body and returns to $view page $page", async ({ view, page, query }) => {
    const user = userEvent.setup();
    const fetchMock = stubFetch(respond(204));
    target.render(view, page);

    await user.click(button());

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe(target.endpoint);
    expect(init).toMatchObject({ method: "POST", credentials: "same-origin" });
    expect(init?.body).toBeUndefined();
    expect(init?.signal).toBeInstanceOf(AbortSignal);
    await waitFor(() => expect(push).toHaveBeenCalledWith(`${target.queue}?${query}&notice=contacted`));
    expect(push).toHaveBeenCalledOnce();
    expect(refresh).toHaveBeenCalledOnce();
  });

  test("accepts a success with a JSON body as before", async () => {
    const user = userEvent.setup();
    stubFetch(respond(200, { id: "row-1" }));
    target.render("due", 1);
    await user.click(button());
    await waitFor(() => expect(push).toHaveBeenCalledWith(`${target.queue}?page=1&notice=contacted`));
  });

  // Criterion 2: accurate conflicts.
  test("only invalid_status returns with the changed notice", async () => {
    const user = userEvent.setup();
    stubFetch(respond(409, errorBody("invalid_status")));
    target.render("all", 2);
    await user.click(button());
    await waitFor(() => expect(push).toHaveBeenCalledWith(`${target.queue}?view=all&page=2&notice=changed`));
    expect(push).toHaveBeenCalledOnce();
    expect(refresh).toHaveBeenCalledOnce();
  });

  test.each([
    { case: "patient_inactive", response: () => respond(409, errorBody("patient_inactive")), copy: "This patient is inactive." },
    { case: "an unknown 409", response: () => respond(409, errorBody("something_else")), copy: "Something went wrong." },
    { case: "a 409 with no body", response: () => respond(409), copy: "Something went wrong." },
    { case: "a 403", response: () => respond(403, errorBody("forbidden")), copy: "You do not have access." },
    { case: "a 403 with a malformed body", response: () => respond(403, "not json"), copy: "You do not have access." },
    { case: "a 404", response: () => respond(404, errorBody("not_found")), copy: "Something went wrong." },
    { case: "a 500", response: () => respond(500, "<html>synthetic-raw-message</html>"), copy: "Something went wrong." },
    { case: "a malformed error body", response: () => respond(409, { error: "synthetic-raw-message" }), copy: "Something went wrong." },
  ])("$case shows fixed copy and stays on the page", async ({ response, copy }) => {
    const user = userEvent.setup();
    stubFetch(response());
    target.render("due", 1);
    await user.click(button());
    expect(await screen.findByRole("alert")).toHaveTextContent(copy);
    expect(document.body).not.toHaveTextContent("synthetic-raw-message");
    expect(document.body).not.toHaveTextContent(ID);
    expect(push).not.toHaveBeenCalled();
    expect(refresh).not.toHaveBeenCalled();
    expect(button()).toBeEnabled();
  });

  // Criterion 3: bounded failure and recovery.
  test("a timeout clears pending, shows fixed copy, and only a deliberate retry sends again", async () => {
    vi.useFakeTimers();
    const fetchMock = hangingFetch();
    vi.stubGlobal("fetch", fetchMock);
    target.render("due", 1);

    fireEvent.click(button());
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(button()).toBeDisabled();
    await passTime(REQUEST_TIMEOUT_MS - 1);
    expect(button()).toBeDisabled();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();

    await passTime(1);
    expect(screen.getByRole("alert")).toHaveTextContent("Could not reach the server.");
    expect(button()).toBeEnabled();
    await passTime(10 * REQUEST_TIMEOUT_MS);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(push).not.toHaveBeenCalled();

    fireEvent.click(button());
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  test("a network failure shows fixed copy, and a retry that meets a conflict is handled by the server answer", async () => {
    const user = userEvent.setup();
    // The first attempt may have committed, so the retry's 409 invalid_status is the truth.
    const fetchMock = vi
      .fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>()
      .mockRejectedValueOnce(new TypeError("failed"))
      .mockResolvedValueOnce(respond(409, errorBody("invalid_status")));
    vi.stubGlobal("fetch", fetchMock);
    target.render("due", 1);

    await user.click(button());
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not reach the server.");
    expect(push).not.toHaveBeenCalled();

    await user.click(button());
    await waitFor(() => expect(push).toHaveBeenCalledWith(`${target.queue}?page=1&notice=changed`));
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  // Criterion 4: submission behavior.
  test("rapid clicks send one request and navigate once", async () => {
    const user = userEvent.setup();
    let resolveFetch: (response: Response) => void = () => undefined;
    const fetchMock = vi.fn(() => new Promise<Response>((resolve) => { resolveFetch = resolve; }));
    vi.stubGlobal("fetch", fetchMock);
    target.render("due", 1);

    const first = user.click(button());
    const second = user.click(button());
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(button()).toBeDisabled();
    resolveFetch(respond(204));
    await Promise.all([first, second]);
    await waitFor(() => expect(push).toHaveBeenCalledOnce());

    await user.click(button());
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(push).toHaveBeenCalledOnce();
  });

  test("a failed attempt releases the guard for a deliberate second attempt", async () => {
    const user = userEvent.setup();
    const fetchMock = stubFetch(respond(500), respond(204));
    target.render("due", 1);

    await user.click(button());
    expect(await screen.findByRole("alert")).toHaveTextContent("Something went wrong.");
    expect(button()).toBeEnabled();

    await user.click(button());
    await waitFor(() => expect(push).toHaveBeenCalledWith(`${target.queue}?page=1&notice=contacted`));
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});
