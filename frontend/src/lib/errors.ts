// Shared error-message extraction for ApiError bodies (FastAPI detail string | list | object).
export function errorFrom(e: unknown): string {
  const apiError = e as { body?: { detail?: unknown }; message?: string };
  const detail = apiError?.body?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && (detail[0] as { msg?: string })?.msg) return String((detail[0] as { msg: string }).msg).replace("Value error, ", "");
  if (detail && typeof detail === "object" && "message" in detail) return String((detail as { message: string }).message);
  return apiError?.message ?? "Something went wrong. Try again.";
}
