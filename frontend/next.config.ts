import type { NextConfig } from "next";

/**
 * Next.js configuration for MeetBuddy.
 * `images.unoptimized` ensures static local assets in `public/images/`
 * render reliably across local dev and static/cloud deployments.
 */
const nextConfig: NextConfig = {
  images: {
    unoptimized: true,
  },
};

export default nextConfig;
