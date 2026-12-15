import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // A static site: every page is a client component that talks to the API from the browser,
  // so it can be served from any static host (Cloudflare). Check pages are /check?id=...
  output: "export",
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
