import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // the default corner covers the account menu
  devIndicators: { position: "bottom-right" },
  // only allow github avatars, e.g. https://avatars.githubusercontent.com/u/123?v=4
  images: {
    remotePatterns: [
      { protocol: "https", hostname: "avatars.githubusercontent.com", pathname: "/u/**", search: "?v=4" },
    ],
  },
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
