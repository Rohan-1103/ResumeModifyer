import { z } from "zod";

const publicSchema = z.object({
  apiBaseUrl: z.url().refine((value) => {
    try {
      const url = new URL(value);
      return ["http:", "https:"].includes(url.protocol) &&
        !url.username && !url.password && !url.search && !url.hash;
    } catch { return false; }
  }),
});

export function parsePublicEnv(input: unknown) {
  const result = publicSchema.safeParse(input);
  if (!result.success) {
    throw new Error("NEXT_PUBLIC_API_BASE_URL must be a valid HTTP(S) API URL without credentials.");
  }
  return { apiBaseUrl: result.data.apiBaseUrl.replace(/\/+$/, "") };
}

export function getPublicEnv() {
  // An explicit allowlist: never spread process.env or forward server secrets.
  return parsePublicEnv({ apiBaseUrl: process.env.NEXT_PUBLIC_API_BASE_URL });
}
