import { z } from "zod";
import { getPublicEnv } from "@/lib/env";

const meta = z.object({ request_id: z.uuid(), document_revision: z.number().int().nonnegative().nullable() });
const envelope = z.discriminatedUnion("success", [
  z.object({
    success: z.literal(true),
    data: z.object({ status: z.literal("ok"), service: z.literal("ResumeModifier") }),
    error: z.null(), meta,
  }),
  z.object({
    success: z.literal(false), data: z.null(), meta,
    error: z.object({ code: z.string(), message: z.string(), details: z.unknown() }),
  }),
]);

export class ApiClientError extends Error {
  constructor(public readonly code: "NETWORK_ERROR" | "SERVICE_UNAVAILABLE" | "INVALID_RESPONSE") {
    super(code === "INVALID_RESPONSE" ? "The service returned an unexpected response." :
      "The service is unavailable. Please try again.");
    this.name = "ApiClientError";
  }
}

export async function checkHealth(signal?: AbortSignal): Promise<void> {
  let response: Response;
  try {
    response = await fetch(`${getPublicEnv().apiBaseUrl}/health`, {
      cache: "no-store", credentials: "omit", signal,
    });
  } catch {
    if (signal?.aborted) throw new DOMException("Request cancelled", "AbortError");
    throw new ApiClientError("NETWORK_ERROR");
  }
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    throw new ApiClientError("INVALID_RESPONSE");
  }
  const parsed = envelope.safeParse(body);
  if (!parsed.success) throw new ApiClientError("INVALID_RESPONSE");
  if (!response.ok || !parsed.data.success) throw new ApiClientError("SERVICE_UNAVAILABLE");
}
