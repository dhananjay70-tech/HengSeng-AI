import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { resolve } from "path";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "lucide-react": resolve(__dirname, "src/lucide-stub.jsx"),
    },
  },
  server: {
    port: 5173,
    host: "127.0.0.1",
  },
});
