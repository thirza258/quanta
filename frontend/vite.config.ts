import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import curriculumSplit from "./vite-plugins/curriculum";
import i8n from "./vite-plugins/i8n";
import { localeConfig } from "./src/i8n/config";

/** The production origin for canonical and hreflang URLs, as the sitemap uses. */
const siteUrl = (
  process.env.VITE_SITE_URL ||
  process.env.SITE_URL ||
  localeConfig.siteUrl
).replace(/\/+$/, "");

export default defineConfig({
  define: {
    "import.meta.env.VITE_SITE_URL": JSON.stringify(siteUrl),
  },
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
      "@content": fileURLToPath(new URL("../content", import.meta.url)),
    },
  },
  plugins: [react(), tailwindcss(), curriculumSplit(), i8n()],
  server: {
    fs: {
      allow: [".", "../content/catalog", "../content/labs", "../node_modules"].map((directory) =>
        fileURLToPath(new URL(directory, import.meta.url)),
      ),
    },
    proxy: { "/api": process.env.API_TARGET || "http://127.0.0.1:8000" },
  },
  preview: {
    proxy: { "/api": process.env.API_TARGET || "http://127.0.0.1:8000" },
  },
  build: {
    rollupOptions: {
      output: {
        /**
         * A function, not the object form, and React first.
         *
         * The object form assigns each listed package's whole dependency
         * subgraph to that chunk, so `recharts` dragged react-dom into
         * `charts`. The entry needs React, so it then statically imported the
         * charting chunk, and Vite emitted a modulepreload for it: every
         * first paint downloaded 598 kB of charting libraries and 405 kB of
         * KaTeX before anything was drawn. Matching on the module path
         * instead, with React claimed before anything that depends on it,
         * leaves `charts` reachable only through the simulator's and the
         * research pages' dynamic imports, which is where it belongs.
         */
        manualChunks(id: string) {
          if (/node_modules\/(react|react-dom|scheduler)\//.test(id))
            return "react";
          if (
            /node_modules\/(katex|rehype-katex|remark-math|remark-gfm|react-markdown)\//.test(
              id,
            )
          )
            return "math";
          if (/node_modules\/(lightweight-charts|recharts)\//.test(id))
            return "charts";
          return undefined;
        },
      },
    },
  },
});
