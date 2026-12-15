import type { NextConfig } from "next";

// Static export: the API container serves apps/web/out at "/".
// Cache Components and Partial Prefetching are not supported with
// output: "export", so they stay off here.
const nextConfig: NextConfig = {
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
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
