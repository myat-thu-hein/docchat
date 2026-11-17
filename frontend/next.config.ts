import type { NextConfig } from "next";

/**
 * The browser talks to the API through this app at /api/* (same origin), and Next.js
 * forwards it to the backend. Benefits: auth cookies are first-party (Safari and other
 * browsers block third-party cookies), and no CORS setup is needed.
 *
 * BACKEND_URL is read at build time (rewrites are compiled into the build).
 */
const backendUrl = (process.env.BACKEND_URL ?? "http://localhost:8000").replace(/\/$/, "");

const nextConfig: NextConfig = {
  // Produces a minimal self-contained server in .next/standalone for the Docker image.
  output: "standalone",
  poweredByHeader: false,
  // gzip would buffer Server-Sent Events, so streamed answers would arrive all at once.
  compress: false,
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backendUrl}/:path*` }];
  },
};

export default nextConfig;
