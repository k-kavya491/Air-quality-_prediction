import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { resolve } from "path";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      // Fix recharts peer dep resolution in Vite 8 / Rolldown
      "react-is": resolve(__dirname, "node_modules/react-is"),
    },
  },
  optimizeDeps: {
    include: ["recharts", "react-is"],
  },
});
