import type { NextConfig } from "next";
import { getPublicEnv } from "./lib/env";

getPublicEnv();

const config: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  reactStrictMode: true,
};

export default config;
