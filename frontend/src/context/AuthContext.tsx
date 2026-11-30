import { createContext, useContext, useState, useEffect } from "react";
import type { ReactNode } from "react";
import {
  loginUser,
  googleLogin,
  logoutUser,
  getMe,
  refreshToken,
  type User,
  type LoginPayload,
} from "../api/auth";
import { setAccessToken } from "../api/client";
import { useQueryClient } from "@tanstack/react-query";

interface AuthContextType {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (credentials: LoginPayload) => Promise<void>;
  loginWithGoogle: (credential: string) => Promise<void>;
  logout: () => Promise<void>;
  refetchUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const queryClient = useQueryClient();

  const refetchUser = async () => {
    try {
      const res = await getMe();
      setUser(res.data);
    } catch {
      setUser(null);
    }
  };

  useEffect(() => {
    // Attempt session restoration on page load via HttpOnly rotating refresh token
    const restoreSession = async () => {
      try {
        const data = await refreshToken();
        if (data.access_token) {
          const userRes = await getMe();
          setUser(userRes.data);
        }
      } catch {
        setUser(null);
        setAccessToken(null);
      } finally {
        setIsLoading(false);
      }
    };

    restoreSession();

    const handleExpired = () => {
      setUser(null);
      setAccessToken(null);
      queryClient.clear();
    };

    window.addEventListener("auth:session-expired", handleExpired);
    return () => window.removeEventListener("auth:session-expired", handleExpired);
  }, [queryClient]);

  const login = async (credentials: LoginPayload) => {
    const data = await loginUser(credentials);
    if (data.user) {
      setUser(data.user);
    } else {
      const userRes = await getMe();
      setUser(userRes.data);
    }
  };

  const loginWithGoogle = async (credential: string) => {
    const data = await googleLogin(credential);
    if (data.user) {
      setUser(data.user);
    } else {
      const userRes = await getMe();
      setUser(userRes.data);
    }
  };

  const logout = async () => {
    try {
      await logoutUser();
    } finally {
      setUser(null);
      setAccessToken(null);
      queryClient.clear();
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: !!user,
        isLoading,
        login,
        loginWithGoogle,
        logout,
        refetchUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
