import { readdir, readFile } from "node:fs/promises";
import path from "node:path";

// Public test canaries, not credentials. Seed these server-only values during the build.
const canaries = ["U01_PRIVATE_PROVIDER_CANARY_7d82", "U01_PRIVATE_DATABASE_CANARY_5b41"];
if (process.env.GROQ_API_KEY !== canaries[0] || process.env.DATABASE_URL !== canaries[1]) {
  throw new Error("Run the build and this check with the documented private test canaries.");
}
let inspected = 0;

async function inspect(directory, extensions) {
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const file = path.join(directory, entry.name);
    if (entry.isDirectory()) await inspect(file, extensions);
    else if (extensions.some((extension) => file.endsWith(extension))) {
      const content = await readFile(file, "utf8");
      if (canaries.some((canary) => content.includes(canary))) throw new Error("Server-secret canary reached a public build artifact.");
      inspected++;
    }
  }
}

await inspect(".next/static", [".js", ".json", ".css", ".map"]);
await inspect(".next/server/app", [".html", ".rsc"]);
if (!inspected) throw new Error("No build artifacts inspected; run npm run build first.");
console.log(`Verified ${inspected} public build artifacts: no server-secret canaries.`);
