import axios, { type AxiosRequestConfig } from "axios";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

let inMemoryToken: string | null = null;
let isRefreshing = false;
let failedQueue: Array<{
  resolve: (token: string) => void;
  reject: (err: any) => void;
}> = [];

export function setAccessToken(token: string | null) {
  inMemoryToken = token;
}

export function getAccessToken(): string | null {
  return inMemoryToken;
}

const processQueue = (error: any, token: string | null = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error);
    } else if (token) {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

function getCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(new RegExp(`(^|;\\s*)(${name})=([^;]*)`));
  return match ? decodeURIComponent(match[3]) : null;
}

const client = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true, // Send HttpOnly refresh cookies
  timeout: 12000, // 12-second bounded timeout default to prevent infinite loading
  headers: {
    "Content-Type": "application/json",
  },
});

client.interceptors.request.use((config) => {
  if (inMemoryToken && config.headers) {
    config.headers.Authorization = `Bearer ${inMemoryToken}`;
  }

  // Double-submit CSRF protection: read XSRF-TOKEN cookie and pass in X-CSRF-Token header
  const xsrfToken = getCookie("XSRF-TOKEN");
  const method = config.method?.toLowerCase() || "get";
  if (xsrfToken && config.headers && ["post", "put", "patch", "delete"].includes(method)) {
    config.headers["X-CSRF-Token"] = xsrfToken;
  }

  // Allow longer bounded timeouts for AI inference and manual probe checks
  if (config.url?.includes("/api/ai") || config.url?.includes("/check") || config.url?.includes("/test-email")) {
    config.timeout = 35000;
  }

  return config;
});

client.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config as AxiosRequestConfig & { _retry?: boolean };

    // Network error / offline check
    if (!error.response && error.code === "ERR_NETWORK") {
      console.warn("Backend API is currently unreachable. Operating in offline/degraded mode.");
    }

    // Avoid infinite loop on auth endpoints
    if (
      error.response?.status === 401 &&
      !originalRequest._retry &&
      !originalRequest.url?.includes("/api/auth/login") &&
      !originalRequest.url?.includes("/api/auth/register") &&
      !originalRequest.url?.includes("/api/auth/refresh")
    ) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then((token) => {
            if (originalRequest.headers) {
              originalRequest.headers.Authorization = `Bearer ${token}`;
            }
            return client(originalRequest);
          })
          .catch((err) => Promise.reject(err));
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const xsrfToken = getCookie("XSRF-TOKEN");
        const refreshHeaders: Record<string, string> = {};
        if (xsrfToken) {
          refreshHeaders["X-CSRF-Token"] = xsrfToken;
        }

        const { data } = await axios.post(
          `${API_BASE_URL}/api/auth/refresh`,
          {},
          { withCredentials: true, headers: refreshHeaders }
        );

        const newToken = data.access_token;
        setAccessToken(newToken);
        processQueue(null, newToken);

        if (originalRequest.headers) {
          originalRequest.headers.Authorization = `Bearer ${newToken}`;
        }
        return client(originalRequest);
      } catch (refreshErr) {
        processQueue(refreshErr, null);
        setAccessToken(null);
        // Dispatch logout event so UI reacts smoothly
        window.dispatchEvent(new Event("auth:session-expired"));
        return Promise.reject(refreshErr);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

export default client;
