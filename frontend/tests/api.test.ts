import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiClientError, checkHealth } from "@/lib/api";

const meta = { request_id: "c64b9e2a-289d-443b-b108-e6208f6f02d8", document_revision: null };
const ok = { success: true, data: { status: "ok", service: "ResumeModifier" }, error: null, meta };

beforeEach(() => vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://localhost:8000/api/v1"));
afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); });

describe("validated API client", () => {
  it("accepts a healthy standard envelope without forwarding credentials", async () => {
    const fetcher = vi.fn().mockResolvedValue(Response.json(ok));
    vi.stubGlobal("fetch", fetcher);
    await expect(checkHealth()).resolves.toBeUndefined();
    expect(fetcher).toHaveBeenCalledWith("http://localhost:8000/api/v1/health", expect.objectContaining({ credentials: "omit", cache: "no-store" }));
  });
  it("U01-T07 normalizes network failures without raw details", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("private-network-detail")));
    await expect(checkHealth()).rejects.toMatchObject({ code: "NETWORK_ERROR" });
    await expect(checkHealth()).rejects.not.toThrow("private-network-detail");
  });
  it.each([{}, { ...ok, meta: { request_id: "spoofed" } }, { ...ok, data: { status: "wrong" } }])("rejects malformed envelopes", async (body) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(body)));
    await expect(checkHealth()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  });
  it("normalizes non-JSON errors", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("private HTML", { status: 500 })));
    await expect(checkHealth()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  });
  it("does not expose raw messages in valid error envelopes", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ success: false, data: null, meta,
      error: { code: "INTERNAL_ERROR", message: "private-driver-message", details: null } }, { status: 503 })));
    await expect(checkHealth()).rejects.toMatchObject({ code: "SERVICE_UNAVAILABLE" });
    await expect(checkHealth()).rejects.not.toThrow("private-driver-message");
  });
  it("rejects HTTP errors even with a success body", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(ok, { status: 500 })));
    await expect(checkHealth()).rejects.toBeInstanceOf(ApiClientError);
  });
  it("preserves cancellation", async () => {
    const controller = new AbortController(); controller.abort();
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("aborted")));
    await expect(checkHealth(controller.signal)).rejects.toMatchObject({ name: "AbortError" });
  });
});
