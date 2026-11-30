import client, { setAccessToken } from "./client";

export interface User {
  id: number;
  name: string;
  email: string;
  role: "USER" | "ADMIN";
  is_verified: boolean;
  created_at: string;
}

export interface RegisterPayload {
  name: string;
  email: string;
  password: string;
  confirm_password?: string;
  accept_terms?: boolean;
}

export interface LoginPayload {
  email: string;
  password: string;
  remember_me?: boolean;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user?: User;
}

export interface SessionInfo {
  id: number;
  user_agent?: string;
  ip_address?: string;
  created_at: string;
  expires_at: string;
  last_active_at: string;
  is_current: boolean;
}

export const registerUser = (payload: RegisterPayload) =>
  client.post<User>("/api/auth/register", payload);

export const loginUser = async (payload: LoginPayload) => {
  const res = await client.post<AuthResponse>("/api/auth/login", payload);
  if (res.data.access_token) {
    setAccessToken(res.data.access_token);
  }
  return res.data;
};

export const googleLogin = async (credential: string) => {
  const res = await client.post<AuthResponse>("/api/auth/google", { credential });
  if (res.data.access_token) {
    setAccessToken(res.data.access_token);
  }
  return res.data;
};

export const refreshToken = async () => {
  const res = await client.post<AuthResponse>("/api/auth/refresh");
  if (res.data.access_token) {
    setAccessToken(res.data.access_token);
  }
  return res.data;
};

export const logoutUser = async () => {
  try {
    await client.post("/api/auth/logout");
  } finally {
    setAccessToken(null);
  }
};

export const logoutAllSessions = async () => {
  try {
    await client.post("/api/auth/logout-all");
  } finally {
    setAccessToken(null);
  }
};

export const getMe = () => client.get<User>("/api/auth/me");

export const updateProfile = (data: { name?: string; email?: string }) =>
  client.put<User>("/api/auth/me", data);

export const changePassword = (data: {
  current_password: string;
  new_password: string;
  confirm_new_password: string;
}) => client.post("/api/auth/change-password", data);

export const forgotPassword = (email: string) =>
  client.post("/api/auth/forgot-password", { email });

export const resetPassword = (data: {
  token: string;
  new_password: string;
  confirm_new_password?: string;
}) => client.post("/api/auth/reset-password", data);

export const verifyEmail = (token: string) =>
  client.post("/api/auth/verify-email", { token });

export const resendVerification = (email: string) =>
  client.post("/api/auth/resend-verification", { email });

export const getSessions = () => client.get<SessionInfo[]>("/api/auth/sessions");

export const revokeSession = (sessionId: number) =>
  client.delete(`/api/auth/sessions/${sessionId}`);

export const deleteAccount = (password: string) =>
  client.delete("/api/auth/account", { data: { password } });

export const exportUserData = async () => {
  const res = await client.get("/api/auth/export-data");
  const blob = new Blob([JSON.stringify(res.data, null, 2)], { type: "application/json" });
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `api_monitor_data_${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  window.URL.revokeObjectURL(url);
};
