"use client";

import { useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { api, clearToken, getToken, setToken } from "./api";
import type { Quota, User } from "./types";

interface AuthState {
  user: User | null;
  quota: Quota | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  signup: (email: string, password: string, inviteCode?: string) => Promise<void>;
  logout: () => void;
  refreshQuota: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [quota, setQuota] = useState<Quota | null>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();

  const refreshQuota = useCallback(async () => {
    try {
      setQuota(await api.quota());
    } catch {
      setQuota(null);
    }
  }, []);

  useEffect(() => {
    async function restore() {
      if (!getToken()) {
        setLoading(false);
        return;
      }
      try {
        setUser(await api.me());
        await refreshQuota();
      } catch {
        clearToken();
      } finally {
        setLoading(false);
      }
    }
    restore();
  }, [refreshQuota]);

  const finish = useCallback(
    async (token: string) => {
      setToken(token);
      setUser(await api.me());
      await refreshQuota();
      router.push("/library");
    },
    [refreshQuota, router],
  );

  const login = useCallback(
    async (email: string, password: string) => {
      const { access_token } = await api.login(email, password);
      await finish(access_token);
    },
    [finish],
  );

  const signup = useCallback(
    async (email: string, password: string, inviteCode?: string) => {
      const { access_token } = await api.signup(email, password, inviteCode);
      await finish(access_token);
    },
    [finish],
  );

  const logout = useCallback(() => {
    clearToken();
    setUser(null);
    setQuota(null);
    router.push("/login");
  }, [router]);

  const value = useMemo(
    () => ({ user, quota, loading, login, signup, logout, refreshQuota }),
    [user, quota, loading, login, signup, logout, refreshQuota],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}

export function useRequireAuth() {
  const auth = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!auth.loading && !auth.user) router.replace("/login");
  }, [auth.loading, auth.user, router]);

  return auth;
}
