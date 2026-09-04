import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { AuthUser } from "../types/api";
import { api } from "../lib/api";

interface AuthState {
  user: AuthUser | null;
  token: string | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<AuthUser>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [token, setToken] = useState<string | null>(() =>
    localStorage.getItem("user_system_token"),
  );
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .getMe()
      .then((u) => {
        setUser(u);
        localStorage.setItem("user_system_user", JSON.stringify(u));
      })
      .catch(() => {
        setToken(null);
        localStorage.removeItem("user_system_token");
        localStorage.removeItem("user_system_user");
      })
      .finally(() => setLoading(false));
  }, [token]);

  const login = useCallback(async (username: string, password: string): Promise<AuthUser> => {
    const result = await api.login({ username, password });
    if (result.access_token) {
      localStorage.setItem("user_system_token", result.access_token);
      setToken(result.access_token);
      const userData: AuthUser = {
        id: result.id,
        username: result.username,
        role: result.role,
        status: result.status,
        parent_user_id: result.parent_user_id,
      };
      setUser(userData);
      localStorage.setItem("user_system_user", JSON.stringify(userData));
    }
    return result;
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } catch {
      // Clear local auth state even if the remote session is already invalid.
    }
    localStorage.removeItem("user_system_token");
    localStorage.removeItem("user_system_user");
    setUser(null);
    setToken(null);
  }, []);

  const value = useMemo<AuthState>(
    () => ({ user, token, loading, login, logout }),
    [user, token, loading, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
