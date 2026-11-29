import { cp } from "node:fs/promises";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

// Match the Docker standalone package for a native production smoke/run as well.
const root = fileURLToPath(new URL("../", import.meta.url));
await cp(new URL("../.next/static", import.meta.url), new URL("../.next/standalone/.next/static", import.meta.url), { recursive: true });
await cp(new URL("../public", import.meta.url), new URL("../.next/standalone/public", import.meta.url), { recursive: true });
const child = spawn(process.execPath, [".next/standalone/server.js"], {
  cwd: root,
  env: { ...process.env, HOSTNAME: "127.0.0.1" },
  stdio: "inherit",
});
process.on("SIGINT", () => child.kill("SIGINT"));
process.on("SIGTERM", () => child.kill("SIGTERM"));
child.on("exit", (code) => { process.exitCode = code ?? 1; });
child.on("error", () => { console.error("Unable to start the standalone server; run npm run build first."); process.exitCode = 1; });
