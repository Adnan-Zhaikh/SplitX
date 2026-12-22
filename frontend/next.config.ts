import type { NextConfig } from "next";

const BACKEND_ORIGIN = (process.env.BACKEND_ORIGIN || "http://localhost:8000").replace(/\/+$/, "");

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Django's routes end with "/". Without this Next.js redirects `/api/auth/login/` to
  // `/api/auth/login` before the API proxy (src/app/api/[...path]/route.ts) can see it.
  skipTrailingSlashRedirect: true,
  async rewrites() {
    // Uploaded files (avatars, group images, receipts). The API itself is proxied by
    // src/app/api/[...path]/route.ts, which has to preserve Django's trailing slashes.
    return [{ source: "/media/:path*", destination: `${BACKEND_ORIGIN}/media/:path*` }];
  },
};

export default nextConfig;
