import type { NextConfig } from "next";

// Standalone output is only needed for the Docker image. Vercel runs its own
// build pipeline and does not want it.
const nextConfig: NextConfig = {
  ...(process.env.BUILD_STANDALONE === "1" ? { output: "standalone" as const } : {}),
  poweredByHeader: false,
  reactStrictMode: true,
};

export default nextConfig;
