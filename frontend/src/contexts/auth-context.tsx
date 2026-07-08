"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { useRouter } from "next/navigation";
import { api, AuthTokens, setAccessToken, User } from "@/lib/api";
import { getAccessToken } from "@/lib/auth-token";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  loginPortal: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  isClientUser: boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

async function fetchMe(): Promise<User | null> {
  try {
    const { data } = await api.get<{ user: User }>("/auth/me");
    if (data.user.role === "client") return null;
    return data.user;
  } catch {
    try {
      const { data } = await api.get<{ user: User }>("/auth/portal/me");
      return data.user;
    } catch {
      return null;
    }
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();

  const refreshUser = useCallback(async () => {
    const me = await fetchMe();
    setUser(me);
  }, []);

  useEffect(() => {
    const onLoginPage =
      typeof window !== "undefined" &&
      (window.location.pathname === "/login" ||
        window.location.pathname === "/portal/login");
    if (onLoginPage && !getAccessToken()) {
      setLoading(false);
      return;
    }
    refreshUser().finally(() => setLoading(false));
  }, [refreshUser]);

  const login = useCallback(
    async (email: string, password: string) => {
      const { data } = await api.post<AuthTokens>("/auth/login", {
        email,
        password,
      });
      setAccessToken(data.accessToken);
      setUser(data.user);
      router.push("/");
      router.refresh();
    },
    [router]
  );

  const loginPortal = useCallback(
    async (email: string, password: string) => {
      const { data } = await api.post<AuthTokens>("/auth/portal/login", {
        email,
        password,
      });
      setAccessToken(data.accessToken);
      setUser(data.user);
      router.push("/portal");
      router.refresh();
    },
    [router]
  );

  const logout = useCallback(async () => {
    const wasClient = user?.role === "client";
    try {
      await api.post("/auth/logout");
    } finally {
      setAccessToken(null);
      setUser(null);
      router.push(wasClient ? "/portal/login" : "/login");
      router.refresh();
    }
  }, [router, user?.role]);

  const isClientUser = user?.role === "client";

  const value = useMemo(
    () => ({ user, loading, login, loginPortal, logout, refreshUser, isClientUser }),
    [user, loading, login, loginPortal, logout, refreshUser, isClientUser]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
