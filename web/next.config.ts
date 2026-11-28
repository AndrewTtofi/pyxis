import type { NextConfig } from "next";

// Security headers on every page, so they hold wherever the web app runs: the single-VM deploy's Caddy
// sets the same family (deploy/Caddyfile), but Azure Container Apps and local runs have no proxy in
// front. No script CSP: Next.js inlines its bootstrap scripts (docs/security.md, production checklist).
const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  // The assistant's voice input needs the microphone on our own origin.
  { key: "Permissions-Policy", value: "camera=(), microphone=(self), geolocation=()" },
  {
    key: "Content-Security-Policy",
    value: "frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'",
  },
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  // Self-contained server bundle for the Docker image.
  output: "standalone",
  // Parallel local stacks (one per port) each need their own build dir: NEXT_DIST_DIR=.next-<name>.
  distDir: process.env.NEXT_DIST_DIR || ".next",
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
