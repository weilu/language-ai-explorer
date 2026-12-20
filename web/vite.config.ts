import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Relative base so the build works at any Posit Connect content subpath.
export default defineConfig({
  base: "./",
  plugins: [react()],
  build: { outDir: "dist", sourcemap: false },
  test: { include: ["src/**/*.test.ts"] },
});
