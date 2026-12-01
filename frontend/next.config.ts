import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: process.env.TRACKSYNC_STANDALONE === "1" ? "standalone" : undefined,
};

export default nextConfig;
