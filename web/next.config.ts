import type { NextConfig } from "next";

const api = process.env.API_URL ?? "http://127.0.0.1:8300";
const isPages = process.env.PAGES === "1";
const basePath = isPages ? (process.env.NEXT_PUBLIC_BASE_PATH ?? "/rain-check") : "";

const config: NextConfig = {
  output: isPages ? "export" : "standalone",
  ...(isPages ? { basePath, trailingSlash: true, images: { unoptimized: true } } : {}),
  agentRules: false,
  devIndicators: false,
  experimental: { agentUpgrade: false },
  ...(!isPages
    ? {
        redirects: async () =>
          [
            ["/quote", "/map"],
            ["/insurer", "/data"],
            ["/replay", "/data#years"],
            ["/model", "/data#odds"],
            ["/info", "/data"],
          ].map(([source, destination]) => ({ source, destination, permanent: false })),
        rewrites: async () => [{ source: "/api/:path*", destination: `${api}/api/:path*` }],
      }
    : {}),
} as NextConfig;

export default config;
