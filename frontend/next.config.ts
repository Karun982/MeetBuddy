import path from "path";
import type { NextConfig } from "next";

/**
 * Next.js configuration for MeetBuddy.
 * - `outputFileTracingRoot` pins tracing to `frontend/` so Vercel and Next.js
 *   ignore legacy root lockfiles.
 * - `images.unoptimized` ensures static local assets render reliably.
 * - `headers()` adds baseline browser security headers across all routes.
 */
const nextConfig: NextConfig = {
  outputFileTracingRoot: path.join(__dirname),
  images: {
    unoptimized: true,
  },
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "SAMEORIGIN" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        ],
      },
    ];
  },
};

export default nextConfig;
