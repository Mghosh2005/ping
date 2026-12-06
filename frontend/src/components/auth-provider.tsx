"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiRequest, getStoredToken, setStoredToken } from "@/lib/api";
import type { UserSummary } from "@/types/ping";

interface AuthContextValue {
  user: UserSummary | null;
  loading: boolean;
  refreshUser: () => Promise<void>;
  setSessionToken: (token: string | null) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  loading: true,
  refreshUser: async () => {},
  setSessionToken: async () => {},
  logout: async () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserSummary | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await apiRequest<UserSummary & { profile?: { full_name?: string; headline?: string } }>("/users/me");
      setUser({
        id: me.id,
        email: me.email,
        role: me.role,
        is_verified: me.is_verified,
        onboarding_completed: me.onboarding_completed,
        timezone: me.timezone,
        full_name: me.profile?.full_name || me.full_name || "",
        headline: me.profile?.headline || me.headline || "",
      });
    } catch {
      setStoredToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const setSessionToken = useCallback(
    async (token: string | null) => {
      setStoredToken(token);
      await refreshUser();
    },
    [refreshUser]
  );

  const logout = useCallback(async () => {
    try {
      await apiRequest("/auth/logout", { method: "POST" });
    } catch {
      // ignore
    }
    setStoredToken(null);
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, refreshUser, setSessionToken, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
