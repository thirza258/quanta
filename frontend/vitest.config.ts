import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vitest/config";
import curriculumSplit from "./vite-plugins/curriculum";
export default defineConfig({
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
      "@content": fileURLToPath(new URL("../content", import.meta.url)),
    },
  },
  // Vitest does not read vite.config.ts here, so the plugin that serves the
  // `virtual:curriculum-*` modules has to be listed again; without it any test
  // that reaches the catalogue would fail to resolve its imports.
  plugins: [curriculumSplit()],
  test: { include: ["src/**/*.test.ts"] },
});
