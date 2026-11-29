import { describe, expect, it, vi, afterEach } from "vitest";
import { getPublicEnv, parsePublicEnv } from "@/lib/env";

afterEach(() => vi.unstubAllEnvs());

describe("public environment boundary", () => {
  it("U01-T08 exports only explicitly public configuration", () => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://api.example.test/api/v1/");
    vi.stubEnv("GROQ_API_KEY", "private-provider-canary");
    vi.stubEnv("DATABASE_URL", "postgresql://private-database-canary");
    expect(getPublicEnv()).toEqual({ apiBaseUrl: "https://api.example.test/api/v1" });
    expect(JSON.stringify(getPublicEnv())).not.toContain("private");
    expect(parsePublicEnv({ apiBaseUrl: "https://api.example.test", secret: "private" })).not.toHaveProperty("secret");
  });
  it.each([undefined, "", "not-a-url", "file:///private", "https://user:private@example.test", "https://example.test/?key=private", "https://example.test/#private"])("rejects invalid configuration safely: %s", (value) => {
    expect(() => parsePublicEnv({ apiBaseUrl: value })).toThrow("NEXT_PUBLIC_API_BASE_URL");
    try { parsePublicEnv({ apiBaseUrl: value }); } catch (error) { expect(String(error)).not.toContain("private"); }
  });
});
