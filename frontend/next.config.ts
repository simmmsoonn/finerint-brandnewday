import type { NextConfig } from "next";

const config: NextConfig = {
  reactStrictMode: true,
  devIndicators: false,
  agentRules: false,
  experimental: { agentUpgrade: false }, // Otherwise "next dev" writes an AGENTS.md here
  turbopack: { root: import.meta.dirname },
};

export default config;
