const envApiUrl = import.meta.env?.VITE_API_URL;
const isDevLocalhost =
  import.meta.env?.DEV &&
  typeof window !== "undefined" &&
  (window.location.hostname === "localhost" ||
    window.location.hostname === "127.0.0.1");

// Default to relative "/api" paths in production (proxied by Nginx in Docker Compose).
// Override with VITE_API_URL when frontend and backend live on different origins.
export const API_BASE_URL = (
  envApiUrl !== undefined && envApiUrl !== ""
    ? envApiUrl
    : isDevLocalhost
    ? "http://localhost:8000"
    : ""
).replace(/\/+$/, "");
