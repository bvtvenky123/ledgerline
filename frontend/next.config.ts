import type { NextConfig } from "next";

// Static export: no server actions, no API routes, no server-only features.
const nextConfig: NextConfig = {
  output: "export",
  images: { unoptimized: true },
  trailingSlash: true,
};
export default nextConfig;
