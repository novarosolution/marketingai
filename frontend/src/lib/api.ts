import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";
import { getApiBase } from "@/lib/api-base";
import { getAccessToken, setAccessToken } from "@/lib/auth-token";

export const api = axios.create({
  baseURL: `${getApiBase()}/api`,
  withCredentials: true,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let isRefreshing = false;
let failedQueue: Array<{
  resolve: (value?: unknown) => void;
  reject: (reason?: unknown) => void;
}> = [];

function processQueue(error: unknown) {
  failedQueue.forEach(({ resolve, reject }) => {
    if (error) reject(error);
    else resolve();
  });
  failedQueue = [];
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as InternalAxiosRequestConfig & {
      _retry?: boolean;
    };

    if (
      error.response?.status === 401 &&
      original &&
      !original._retry &&
      !original.url?.includes("/auth/login") &&
      !original.url?.includes("/auth/portal/login") &&
      !original.url?.includes("/auth/refresh") &&
      !original.url?.includes("/auth/portal/refresh") &&
      !original.url?.includes("/auth/register") &&
      !original.url?.includes("/auth/me") &&
      !original.url?.includes("/auth/portal/me")
    ) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        }).then(() => api(original));
      }

      original._retry = true;
      isRefreshing = true;

      try {
        const isPortal =
          typeof window !== "undefined" &&
          window.location.pathname.startsWith("/portal");
        const refreshPath = isPortal ? "/auth/portal/refresh" : "/auth/refresh";
        const { data } = await api.post<{ accessToken: string }>(refreshPath);
        if (data.accessToken) setAccessToken(data.accessToken);
        processQueue(null);
        return api(original);
      } catch (refreshError) {
        setAccessToken(null);
        processQueue(refreshError);
        if (typeof window !== "undefined") {
          const isPortal = window.location.pathname.startsWith("/portal");
          const loginPath = isPortal ? "/portal/login" : "/login";
          if (!window.location.pathname.startsWith(loginPath)) {
            window.location.href = loginPath;
          }
        }
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

export interface User {
  _id: string;
  name: string;
  email: string;
  role: "founder" | "manager" | "member" | "client";
  teamId: string;
  clientId?: string;
  userType?: "agency" | "client";
  createdAt: string;
}

export interface AuthTokens {
  accessToken: string;
  refreshToken: string;
  user: User;
}

export { setAccessToken };
