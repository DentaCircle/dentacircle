import { requireUser } from "@/features/auth/current-user";
import { canRegisterPatients } from "@/features/patients/access";
import { createdDisplayId, statusFromQuery } from "@/features/patients/links";
import { PatientList, type PatientListProps } from "@/features/patients/patient-list";
import { sessionCookieHeader } from "@/features/patients/session";
import { listPatients } from "@/lib/api/client";
import { isForbidden } from "@/lib/api/errors";
import { pageFromQuery } from "@/lib/page-from-query";

export const dynamic = "force-dynamic";

type PatientsPageProps = {
  searchParams: Promise<{ q?: string; page?: string; created?: string; status?: string }>;
};

const FORBIDDEN: PatientListProps = {
  status: "forbidden",
  items: [],
  total: 0,
  query: "",
  page: 1,
  pageSize: 20,
  statusFilter: "all",
  canCreate: false,
  createdDisplayId: null,
};

export default async function PatientsPage({ searchParams }: PatientsPageProps) {
  const params = await searchParams;
  const user = await requireUser();
  if (!canRegisterPatients(user.roles)) return <PatientList {...FORBIDDEN} />;
  const query = params.q ?? "";
  const page = pageFromQuery(params.page);
  const parsedStatus = statusFromQuery(params.status);
  const result = await listPatients(
    await sessionCookieHeader(),
    page,
    query,
    parsedStatus === "all" ? null : (params.status ?? null),
  );
  return (
    <PatientList
      {...viewProps(
        result,
        query,
        page,
        parsedStatus === "invalid" ? "all" : parsedStatus,
        canRegisterPatients(user.roles),
        createdDisplayId(params.created),
      )}
    />
  );
}

function viewProps(
  result: Awaited<ReturnType<typeof listPatients>>,
  query: string,
  page: number,
  statusFilter: PatientListProps["statusFilter"],
  canCreate: boolean,
  savedId: string | null,
): PatientListProps {
  const shared = {
    query,
    page,
    pageSize: 20,
    statusFilter,
    canCreate,
    createdDisplayId: savedId,
    items: [],
    total: 0,
  };
  if (!result.ok) {
    const forbidden = isForbidden(result.error);
    return { ...shared, status: forbidden ? "forbidden" : "error", canCreate: forbidden ? false : canCreate };
  }
  const items = result.data.items.map((patient) => ({
    id: patient.id,
    displayId: patient.display_id,
    fullName: patient.full_name,
    phone: patient.phone,
    dateOfBirth: patient.date_of_birth,
    status: patient.status,
  }));
  if (result.data.total === 0 && query.trim() === "" && statusFilter === "all") {
    return { ...shared, status: "empty" };
  }
  if (result.data.total === 0) {
    return { ...shared, status: "no-match" };
  }
  return {
    ...shared,
    status: "ready",
    items,
    total: result.data.total,
    page: result.data.page,
    pageSize: result.data.page_size,
  };
}
