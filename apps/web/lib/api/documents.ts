import { readUploadContentType } from "@/features/documents/sizes";
import { type ApiResult, UPLOAD_TIMEOUT_MS } from "@/lib/api/errors";
import {
  idNameData,
  isLabWorkStatus,
  isRecord,
  type LabWorkStatus,
  numberField,
  pageData,
  stringField,
} from "@/lib/api/parse";
import { cookieHeaders, getJson, getJsonFromBrowser, sendJson, sendRequest } from "@/lib/api/requests";

export type DocumentContentType = "application/pdf" | "image/png" | "image/jpeg";

export type DocumentAppointmentLink = {
  id: string;
  starts_at: string;
  type_name: string;
};

export type DocumentFollowUpLink = { id: string; due_on: string };

export type DocumentLabWorkLink = { id: string; title: string; status: LabWorkStatus };

export type DocumentItem = {
  id: string;
  filename: string;
  content_type: DocumentContentType;
  size_bytes: number;
  uploaded_at: string;
  uploaded_by: { id: string; name: string };
  appointment: DocumentAppointmentLink | null;
  follow_up: DocumentFollowUpLink | null;
  lab_work: DocumentLabWorkLink | null;
};

export type DocumentPage = {
  items: DocumentItem[];
  total: number;
  page: number;
  page_size: number;
};

export type DocumentListFilter = {
  appointmentId?: string;
  followUpId?: string;
  labWorkId?: string;
};

export function listDocuments(
  cookieHeader: string,
  patientId: string,
  page: number,
  pageSize = 20,
  filter?: DocumentListFilter,
): Promise<ApiResult<DocumentPage>> {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  if (filter?.appointmentId) params.set("appointment_id", filter.appointmentId);
  if (filter?.followUpId) params.set("follow_up_id", filter.followUpId);
  if (filter?.labWorkId) params.set("lab_work_id", filter.labWorkId);
  return getJson(
    `/patients/${encodeURIComponent(patientId)}/documents?${params.toString()}`,
    documentPageData,
    cookieHeaders(cookieHeader),
  );
}

/** The browser list goes through the `/api` rewrite so the session cookie is sent. */
export function listDocumentsInBrowser(
  patientId: string,
  page: number,
  pageSize = 20,
): Promise<ApiResult<DocumentPage>> {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  return getJsonFromBrowser(
    `/api/patients/${encodeURIComponent(patientId)}/documents?${params.toString()}`,
    documentPageData,
  );
}

export function getDocument(
  cookieHeader: string,
  patientId: string,
  documentId: string,
): Promise<ApiResult<DocumentItem>> {
  return getJson(
    `/patients/${encodeURIComponent(patientId)}/documents/${encodeURIComponent(documentId)}`,
    documentItemData,
    cookieHeaders(cookieHeader),
  );
}

/** Sends the file as the raw request body. The name goes in a header so URLs stay out of logs. */
export async function uploadDocument(
  patientId: string,
  file: File,
  filter?: DocumentListFilter,
): Promise<ApiResult<null>> {
  const contentType = await readUploadContentType(file);
  if (contentType === null) {
    return {
      ok: false,
      error: {
        kind: "api",
        status: 422,
        code: "validation_error",
        message: "That file type is not allowed.",
        requestId: "",
      },
    };
  }
  const params = new URLSearchParams();
  if (filter?.appointmentId) params.set("appointment_id", filter.appointmentId);
  if (filter?.followUpId) params.set("follow_up_id", filter.followUpId);
  if (filter?.labWorkId) params.set("lab_work_id", filter.labWorkId);
  const query = params.toString() === "" ? "" : `?${params.toString()}`;
  return sendRequest(
    `/api/patients/${encodeURIComponent(patientId)}/documents${query}`,
    {
      method: "POST",
      headers: {
        "content-type": contentType,
        "x-document-filename": encodeURIComponent(file.name),
      },
      body: file,
    },
    UPLOAD_TIMEOUT_MS,
  );
}

export function updateDocumentLinks(
  patientId: string,
  documentId: string,
  body: {
    appointment_id?: string | null;
    follow_up_id?: string | null;
    lab_work_id?: string | null;
  },
): Promise<ApiResult<null>> {
  return sendJson(
    "PATCH",
    `/api/patients/${encodeURIComponent(patientId)}/documents/${encodeURIComponent(documentId)}`,
    body,
  );
}

function documentPageData(value: unknown): DocumentPage | null {
  return pageData(value, documentItemData);
}

function documentItemData(value: unknown): DocumentItem | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const filename = stringField(value, "filename");
  const sizeBytes = numberField(value, "size_bytes");
  const uploadedAt = stringField(value, "uploaded_at");
  const contentType = value.content_type;
  if (id === null || filename === null || sizeBytes === null || uploadedAt === null) return null;
  if (!isDocumentContentType(contentType)) return null;
  const uploadedBy = idNameData(value.uploaded_by);
  const appointment = documentAppointmentData(value.appointment);
  const followUp = documentFollowUpData(value.follow_up);
  const labWork = documentLabWorkData(value.lab_work);
  if (
    uploadedBy === null ||
    appointment === undefined ||
    followUp === undefined ||
    labWork === undefined
  ) {
    return null;
  }
  return {
    id,
    filename,
    content_type: contentType,
    size_bytes: sizeBytes,
    uploaded_at: uploadedAt,
    uploaded_by: uploadedBy,
    appointment,
    follow_up: followUp,
    lab_work: labWork,
  };
}

function documentLabWorkData(value: unknown): DocumentLabWorkLink | null | undefined {
  if (value === null) return null;
  if (!isRecord(value)) return undefined;
  const id = stringField(value, "id");
  const title = stringField(value, "title");
  const status = value.status;
  if (id === null || title === null || !isLabWorkStatus(status)) return undefined;
  return { id, title, status };
}

export function documentAppointmentData(value: unknown): DocumentAppointmentLink | null | undefined {
  if (value === null) return null;
  if (!isRecord(value)) return undefined;
  const id = stringField(value, "id");
  const startsAt = stringField(value, "starts_at");
  const typeName = stringField(value, "type_name");
  if (id === null || startsAt === null || typeName === null) return undefined;
  return { id, starts_at: startsAt, type_name: typeName };
}

function documentFollowUpData(value: unknown): DocumentFollowUpLink | null | undefined {
  if (value === null) return null;
  if (!isRecord(value)) return undefined;
  const id = stringField(value, "id");
  const dueOn = stringField(value, "due_on");
  if (id === null || dueOn === null) return undefined;
  return { id, due_on: dueOn };
}

function isDocumentContentType(value: unknown): value is DocumentContentType {
  return value === "application/pdf" || value === "image/png" || value === "image/jpeg";
}
