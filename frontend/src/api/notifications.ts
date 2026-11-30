import client from "./client";

export interface NotificationItem {
  id: number;
  title: string;
  message: string;
  type: "INCIDENT" | "RECOVERY" | "ANOMALY" | "SYSTEM";
  is_read: boolean;
  link?: string | null;
  created_at: string;
}

export interface NotificationPreferences {
  email_enabled: boolean;
  in_app_enabled: boolean;
  slack_webhook_url?: string | null;
  discord_webhook_url?: string | null;
  notify_on_outage: boolean;
  notify_on_recovery: boolean;
  notify_on_anomaly: boolean;
}

export interface TestEmailResponse {
  status: "ACCEPTED" | "FAILED";
  provider: string;
  recipient: string;
  message: string;
}

export const listNotifications = (unreadOnly = false) =>
  client.get<NotificationItem[]>(`/api/notifications?unread_only=${unreadOnly}`).then((r) => r.data);

export const markNotificationRead = (id: number) =>
  client.patch(`/api/notifications/${id}/read`).then((r) => r.data);

export const markAllNotificationsRead = () =>
  client.post("/api/notifications/mark-all-read").then((r) => r.data);

export const getNotificationPreferences = () =>
  client.get<NotificationPreferences>("/api/notifications/preferences").then((r) => r.data);

export const updateNotificationPreferences = (payload: Partial<NotificationPreferences>) =>
  client.put<NotificationPreferences>("/api/notifications/preferences", payload).then((r) => r.data);

export const testNotifications = () =>
  client.post<{ message: string; delivery: Record<string, boolean> }>("/api/notifications/test").then((r) => r.data);

export const sendTestEmail = (toEmail?: string) =>
  client
    .post<TestEmailResponse>("/api/notifications/test-email", toEmail ? { to_email: toEmail } : {})
    .then((r) => r.data);
