import type { NextConfig } from "next";

/**
 * Next.js configuration for MeetBuddy.
 * - `images.unoptimized` ensures static local assets render reliably.
 * - `headers()` adds baseline browser security headers across all routes.
 */
const nextConfig: NextConfig = {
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
