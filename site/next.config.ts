import type { NextConfig } from "next";

const config: NextConfig = {
  output: "export",
  // GitHub Pages serves the site from /<repository>. The deploy workflow sets this.
  basePath: process.env.BASE_PATH || undefined,
};

export default config;
