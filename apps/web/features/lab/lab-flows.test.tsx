import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";

import { ClinicLabScreen } from "@/features/lab/clinic-screen";
import { clinicLabHref, patientLabHref, viewFromQuery } from "@/features/lab/links";
import { isLabNotice, labFailure } from "@/features/lab/notices";
import { labRow, type LabRow } from "@/features/lab/rows";
import { LabStatusActions } from "@/features/lab/status-actions";
import { changeLabWorkStatus, type LabWorkItem } from "@/lib/api/client";
import { pageFromQuery } from "@/lib/page-from-query";

const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("next/navigation", () => ({ useRouter: () => router }));
vi.mock("@/lib/api/client", () => ({ changeLabWorkStatus: vi.fn() }));

const changeStatus = vi.mocked(changeLabWorkStatus);

const item: LabWorkItem = {
  id: "lab-1",
  status: "pending",
  title: "Crown",
  expected_on: "2026-10-12",
  overdue: false,
  appointment: { id: "visit-1", starts_at: "2026-10-05T10:00:00+05:30", type_name: "Crown visit" },
  patient: { id: "p-1", display_id: "P-0001", full_name: "Sample Ada", phone: "9000000001" },
  created_at: "2026-10-05T10:05:00+05:30",
  created_by: { id: "u-1", name: "Sample Desk" },
};

const row: LabRow = labRow(item);

function apiError(status: number, code: string) {
  return {
    ok: false as const,
    error: { kind: "api" as const, status, code, message: "server text 9000000001", requestId: "r" },
  };
}

beforeEach(() => {
  changeStatus.mockReset();
  router.push.mockReset();
  router.refresh.mockReset();
});

describe("the clinic lab list", () => {
  test("lists each row with its patient, title, expected date, status and documents link", () => {
    render(
      <ClinicLabScreen
        status="ready"
        rows={[row, { ...row, id: "lab-2", title: "Bridge", status: "ready", statusLabel: "Ready" }]}
        total={2}
        page={1}
        pageSize={20}
        view="all"
        notice={null}
      />,
    );
    const rows = screen.getAllByRole("row");
    expect(rows).toHaveLength(3);
    expect(rows[1]).toHaveTextContent("Sample Ada");
    expect(rows[1]).toHaveTextContent("P-0001");
    expect(rows[1]).toHaveTextContent("Crown");
    expect(rows[1]).toHaveTextContent("12 Oct 2026");
    expect(rows[1]).toHaveTextContent("Pending");
    expect(rows[2]).toHaveTextContent("Ready");
    expect(screen.getByRole("button", { name: "Mark collected" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "All" })).toHaveAttribute("aria-current", "page");
  });

  test("a failed load says so and shows no table", () => {
    render(
      <ClinicLabScreen
        status="error"
        rows={[]}
        total={0}
        page={1}
        pageSize={20}
        view="open"
        notice={null}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Lab work could not be loaded.");
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  test("a refused load says no access and hides the view links", () => {
    render(
      <ClinicLabScreen
        status="forbidden"
        rows={[]}
        total={0}
        page={1}
        pageSize={20}
        view="open"
        notice={null}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("You do not have access.");
    expect(screen.queryByRole("navigation", { name: "Lab views" })).not.toBeInTheDocument();
  });

  test("paging links appear only when there is another page", () => {
    render(
      <ClinicLabScreen
        status="ready"
        rows={[row]}
        total={45}
        page={2}
        pageSize={20}
        view="open"
        notice={null}
      />,
    );
    expect(screen.getByRole("link", { name: "Previous" })).toHaveAttribute(
      "href",
      "/lab?view=open&page=1",
    );
    expect(screen.getByRole("link", { name: "Next" })).toHaveAttribute(
      "href",
      "/lab?view=open&page=3",
    );
  });
});

describe("a lab status change", () => {
  test("Mark ready sends ready and returns to the list with the ready notice", async () => {
    changeStatus.mockResolvedValue({ ok: true, data: null });
    render(
      <LabStatusActions
        labWorkId="lab-1"
        status="pending"
        returnTo={{ kind: "clinic", view: "open", page: 2 }}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Mark ready" }));
    expect(changeStatus).toHaveBeenCalledWith("lab-1", "ready");
    expect(router.push).toHaveBeenCalledWith("/lab?view=open&page=2&notice=ready");
    expect(router.refresh).toHaveBeenCalled();
  });

  test("Cancel asks first, and Keep sends nothing", async () => {
    render(
      <LabStatusActions
        labWorkId="lab-1"
        status="ready"
        returnTo={{ kind: "patient", patientId: "p-1", page: 1 }}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.getByText("Cancel this lab work? This cannot be undone.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Keep" }));
    expect(changeStatus).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Cancel" })).toBeInTheDocument();
  });

  test("Yes, cancel sends cancelled and returns to the patient list", async () => {
    changeStatus.mockResolvedValue({ ok: true, data: null });
    render(
      <LabStatusActions
        labWorkId="lab-1"
        status="pending"
        returnTo={{ kind: "patient", patientId: "p-1", page: 1 }}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await userEvent.click(screen.getByRole("button", { name: "Yes, cancel" }));
    expect(changeStatus).toHaveBeenCalledWith("lab-1", "cancelled");
    expect(router.push).toHaveBeenCalledWith("/patients/p-1/lab?page=1&notice=cancelled");
  });

  test("a stale change returns with the changed notice instead of an error", async () => {
    changeStatus.mockResolvedValue(apiError(409, "invalid_status"));
    render(
      <LabStatusActions
        labWorkId="lab-1"
        status="pending"
        returnTo={{ kind: "clinic", view: "all", page: 1 }}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Mark ready" }));
    expect(router.push).toHaveBeenCalledWith("/lab?view=all&page=1&notice=changed");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  test("a refused change shows fixed text, never the server text", async () => {
    changeStatus.mockResolvedValue(apiError(409, "patient_inactive"));
    render(
      <LabStatusActions
        labWorkId="lab-1"
        status="pending"
        returnTo={{ kind: "clinic", view: "open", page: 1 }}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Mark ready" }));
    expect(screen.getByRole("alert")).toHaveTextContent("This patient is inactive.");
    expect(screen.queryByText(/9000000001/)).not.toBeInTheDocument();
    expect(router.push).not.toHaveBeenCalled();
  });

  test("a thrown request shows the network message and allows a retry", async () => {
    changeStatus.mockRejectedValueOnce(new Error("offline"));
    render(
      <LabStatusActions
        labWorkId="lab-1"
        status="pending"
        returnTo={{ kind: "clinic", view: "open", page: 1 }}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Mark ready" }));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "The change could not reach the server. Try again.",
    );
    expect(screen.getByRole("button", { name: "Mark ready" })).toBeEnabled();
  });

  test("collected and cancelled rows have no actions", () => {
    const { container } = render(
      <>
        <LabStatusActions
          labWorkId="lab-1"
          status="collected"
          returnTo={{ kind: "clinic", view: "all", page: 1 }}
        />
        <LabStatusActions
          labWorkId="lab-2"
          status="cancelled"
          returnTo={{ kind: "clinic", view: "all", page: 1 }}
        />
      </>,
    );
    expect(container).toBeEmptyDOMElement();
  });
});

describe("lab helpers", () => {
  test("labFailure maps each error to fixed text", () => {
    expect(labFailure({ kind: "timeout", message: "x" })).toBe(
      "The change took too long. Try again.",
    );
    expect(labFailure({ kind: "network", message: "x" })).toBe(
      "The change could not reach the server. Try again.",
    );
    expect(labFailure(apiError(409, "invalid_status").error)).toBe(
      "That lab work has already changed.",
    );
    expect(labFailure(apiError(403, "forbidden").error)).toBe("You do not have access.");
    expect(labFailure(apiError(404, "not_found").error)).toBe("Not found.");
    expect(labFailure(apiError(422, "validation_error").error)).toBe(
      "Check the title and the expected date.",
    );
    expect(labFailure(apiError(500, "internal").error)).toBe("Something went wrong.");
  });

  test("labRow formats the visit, the expected date and who added it", () => {
    expect(row.visit).toBe("Visit: Crown visit, 2026-10-05 10:00");
    expect(row.expectedOn).toBe("12 Oct 2026");
    expect(row.addedBy).toBe("Sample Desk, 2026-10-05 10:05");
    expect(row.documentsHref).toBe("/patients/p-1/documents?lab_work_id=lab-1");
    expect(labRow({ ...item, expected_on: null, appointment: null }).expectedOn).toBe("—");
    expect(labRow({ ...item, appointment: null }).visit).toBeNull();
  });

  test("query parsing falls back to page 1 and the open view", () => {
    expect(pageFromQuery("3")).toBe(3);
    for (const bad of [undefined, "0", "-1", "1.5", "abc", "99999999999999999999"]) {
      expect(pageFromQuery(bad)).toBe(1);
    }
    expect(viewFromQuery("all")).toBe("all");
    expect(viewFromQuery("anything")).toBe("open");
    expect(isLabNotice("ready")).toBe(true);
    expect(isLabNotice("other")).toBe(false);
  });

  test("hrefs carry the page and the notice", () => {
    expect(patientLabHref("p-1", 2)).toBe("/patients/p-1/lab?page=2");
    expect(clinicLabHref("all", 1, "added")).toBe("/lab?view=all&page=1&notice=added");
  });
});
