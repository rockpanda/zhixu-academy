import { readdirSync, unlinkSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

const outDir = resolve(fileURLToPath(new URL(".", import.meta.url)), "../dist");

function dropPreviousBundles() {
  return {
    name: "drop-previous-vue-bundles",
    buildStart() {
      let names = [];
      try {
        names = readdirSync(resolve(outDir, "assets"));
      } catch {
        return;
      }
      for (const name of names) {
        if (/^index-[\w-]+\.(js|css)$/.test(name)) {
          unlinkSync(resolve(outDir, "assets", name));
        }
      }
    },
  };
}

export default defineConfig({
  plugins: [vue(), dropPreviousBundles()],
  build: {
    outDir,
    emptyOutDir: false,
    assetsDir: "assets",
  },
});
