import { validationErrors } from "@/lib/api/errors";

const FIELD_TEXT: Record<string, string> = {
  "title:string_too_short": "Enter a title.",
  "title:string_too_long": "Use 200 characters or fewer.",
  "name:string_too_short": "Enter a service name.",
  "name:string_too_long": "Use 200 characters or fewer.",
};

export function labelError(message: string, field: "title" | "name"): string {
  const first = validationErrors(message)[0];
  if (first === undefined || first.location !== `body.${field}`) return "Check this field.";
  return FIELD_TEXT[`${field}:${first.code}`] ?? "Check this field.";
}
