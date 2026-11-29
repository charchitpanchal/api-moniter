import client from "./client";

export interface MonitoredApi {
  id: number;
  user_id: number;
  name: string;
  url: string;
  method: string;
  expected_status_code: number;
  monitoring_interval: number;
  timeout: number;
  active: boolean;
  headers?: Record<string, string> | null;
  request_body?: Record<string, any> | null;
  created_at: string;
  updated_at: string;
}

export interface MonitoredApiCreate {
  name: string;
  url: string;
  method: string;
  expected_status_code: number;
  monitoring_interval: number;
  timeout: number;
  headers?: Record<string, string> | null;
  request_body?: Record<string, any> | null;
}

export interface MonitoredApiUpdate {
  name?: string;
  url?: string;
  method?: string;
  expected_status_code?: number;
  monitoring_interval?: number;
  timeout?: number;
  active?: boolean;
  headers?: Record<string, string> | null;
  request_body?: Record<string, any> | null;
}

export interface ApiCheck {
  id: number;
  api_id: number;
  status_code: number | null;
  response_time: number | null;
  success: boolean;
  error_message: string | null;
  checked_at: string;
}

export interface ApiMetrics {
  api_id: number;
  total_checks: number;
  successful_checks: number;
  failed_checks: number;
  uptime_percentage: number;
  error_rate: number;
  average_response_time: number | null;
  min_response_time: number | null;
  max_response_time: number | null;
  p50_response_time: number | null;
  p95_response_time: number | null;
  p99_response_time: number | null;
}

export interface ApiStatus {
  api_id: number;
  active: boolean;
  last_check_success: boolean | null;
  last_checked_at: string | null;
  current_status: "HEALTHY" | "DOWN" | "DEGRADED" | "PAUSED" | "PENDING" | "UNKNOWN";
}

export interface OverviewStats {
  total_monitors: number;
  healthy_monitors: number;
  down_monitors: number;
  degraded_monitors: number;
  paused_monitors: number;
  pending_monitors: number;
  overall_uptime: number;
  average_response_time: number;
  active_incidents: number;
  total_incidents: number;
  recent_activity: Array<{
    id: number;
    api_id: number;
    status_code: number | null;
    response_time: number | null;
    success: boolean;
    checked_at: string;
  }>;
  recent_incidents: Array<{
    id: number;
    api_id: number;
    severity: string;
    status: string;
    started_at: string | null;
    last_error: string | null;
  }>;
  severity_distribution: Record<string, number>;
  status_code_distribution: Record<string, number>;
}

export interface TestConnectionPayload {
  url: string;
  method?: string;
  expected_status_code?: number;
  timeout?: number;
  headers?: Record<string, string> | null;
  request_body?: Record<string, any> | null;
}

export interface TestConnectionResponse {
  success: boolean;
  status_code: number | null;
  response_time: number | null;
  error_message: string | null;
  timeout: boolean;
}

export interface AnomalyCheckItem {
  check_id: number;
  checked_at: string;
  response_time: number;
  status_code: number | null;
  success: boolean;
  is_anomaly: boolean;
}

export interface AnomalyDetectionResult {
  api_id: number;
  total_checks_analyzed: number;
  anomalies_found: number;
  anomalies: AnomalyCheckItem[];
}

export const listMonitoredApis = () =>
  client.get<MonitoredApi[]>("/api/monitored-apis").then((r) => r.data);

export const getMonitoredApi = (id: number) =>
  client.get<MonitoredApi>(`/api/monitored-apis/${id}`).then((r) => r.data);

export const createMonitoredApi = (payload: MonitoredApiCreate) =>
  client.post<MonitoredApi>("/api/monitored-apis", payload).then((r) => r.data);

export const updateMonitoredApi = (id: number, payload: MonitoredApiUpdate) =>
  client.put<MonitoredApi>(`/api/monitored-apis/${id}`, payload).then((r) => r.data);

export const deleteMonitoredApi = (id: number) =>
  client.delete(`/api/monitored-apis/${id}`);

export const toggleMonitoredApi = (id: number, enable: boolean) =>
  client.patch<MonitoredApi>(`/api/monitored-apis/${id}/${enable ? "enable" : "disable"}`).then((r) => r.data);

export const testConnection = (payload: TestConnectionPayload) =>
  client.post<TestConnectionResponse>("/api/monitored-apis/test-connection", payload).then((r) => r.data);

export const checkNow = (id: number) =>
  client.post<ApiCheck>(`/api/monitored-apis/${id}/check-now`).then((r) => r.data);

export const getChecks = (id: number, limit = 50) =>
  client.get<ApiCheck[]>(`/api/monitored-apis/${id}/checks?limit=${limit}`).then((r) => r.data);

export const getMetrics = (id: number) =>
  client.get<ApiMetrics>(`/api/monitored-apis/${id}/metrics`).then((r) => r.data);

export const getStatus = (id: number) =>
  client.get<ApiStatus>(`/api/monitored-apis/${id}/status`).then((r) => r.data);

export const getAnomalies = (id: number, limit = 100) =>
  client.get<AnomalyDetectionResult>(`/api/monitored-apis/${id}/anomalies?limit=${limit}`).then((r) => r.data);

export const getOverviewStats = () =>
  client.get<OverviewStats>("/api/monitored-apis/overview/stats").then((r) => r.data);

export const bulkPause = (apiIds: number[]) =>
  client.post("/api/monitored-apis/bulk/pause", { api_ids: apiIds }).then((r) => r.data);

export const bulkResume = (apiIds: number[]) =>
  client.post("/api/monitored-apis/bulk/resume", { api_ids: apiIds }).then((r) => r.data);

export const bulkDelete = (apiIds: number[]) =>
  client.post("/api/monitored-apis/bulk/delete", { api_ids: apiIds }).then((r) => r.data);

export const exportChecksCsv = (apiId: number) => {
  window.open(`${client.defaults.baseURL}/api/monitored-apis/${apiId}/export-csv`, "_blank");
};

export interface AnomalyOverviewItem {
  api_id: number;
  api_name: string;
  api_url: string;
  check_id: number;
  checked_at: string;
  response_time: number;
  status_code: number;
  success: boolean;
  is_anomaly: boolean;
}

export interface OverviewAnomaliesResult {
  total_anomalies: number;
  anomalies: AnomalyOverviewItem[];
}

export const getOverviewAnomalies = (limitPerApi = 50) =>
  client.get<OverviewAnomaliesResult>(`/api/monitored-apis/overview/anomalies?limit_per_api=${limitPerApi}`).then((r) => r.data);

