import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  base: "./", // relative asset paths so the build also works when the server serves it at /app/
  server: { port: 5173, host: true },
});
