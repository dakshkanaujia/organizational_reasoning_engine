import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev server on :3000 (an allowed CORS origin on the backend). The API base is :8000.
export default defineConfig({
  plugins: [react()],
  server: { port: 3000 },
});
