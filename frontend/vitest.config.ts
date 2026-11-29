import { defineConfig } from "vitest/config";
import { fileURLToPath } from "node:url";

export default defineConfig({
  resolve: { alias: { "@": fileURLToPath(new URL("./", import.meta.url)) } },
  test: {
    environment: "jsdom",
    setupFiles: ["./tests/setup.ts"],
    coverage: {
      provider: "v8",
      include: ["lib/**/*.ts", "components/**/*.tsx", "app/page.tsx"],
      thresholds: { statements: 80, functions: 80, lines: 80, branches: 80 },
      reporter: ["text", "json-summary", "lcov"],
    },
  },
});
