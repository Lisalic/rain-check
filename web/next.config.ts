import type { NextConfig } from "next";
const api = process.env.API_URL ?? "http://127.0.0.1:8300";
export default { output: "standalone", agentRules: false, devIndicators: false, experimental: { agentUpgrade: false }, redirects: async () => [["/quote", "/map"], ["/insurer", "/data"], ["/replay", "/data#years"], ["/model", "/data#odds"], ["/info", "/data"]].map(([source, destination]) => ({ source, destination, permanent: false })), rewrites: async () => [{ source: "/api/:path*", destination: `${api}/api/:path*` }] } as NextConfig;
