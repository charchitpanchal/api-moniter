import client from "./client";
import type { RepositoryScan } from "./repositories";

export interface DiscoveredEndpoint {
  id: number;
  repository_id: number;
  repository_name: string | null;
  repository_url: string | null;
  branch: string | null;
  stable_id: string;
  commit_sha: string | null;
  http_method: string;
  path: string;
  framework: string;
  operation_name: string | null;
  summary: string | null;
  description: string | null;
  tags: string[] | null;
  source_file: string | null;
  source_line: number | null;
  required_parameters: Array<{
    name: string;
    in: string;
    required: boolean;
    type: string;
    description?: string;
  }> | null;
  auth_requirements: string[] | null;
  request_body_schema: Record<string, any> | null;
  response_schemas: Record<string, any> | null;
  expected_status_codes: number[] | null;
  discovery_method: "OPENAPI" | "STATIC_ANALYSIS" | "AI_ASSISTED" | "MANUAL";
  confidence: "HIGH" | "MEDIUM" | "LOW";
  confidence_reason: string | null;
  is_sensitive: boolean;
  monitoring_eligible: boolean;
  requires_configuration: boolean;
  latest_source_status: "ADDED" | "MODIFIED" | "REMOVED" | "UNCHANGED" | "REQUIRES_REVIEW";
  custom_config: Record<string, any> | null;
  is_monitored: boolean;
  monitored_api_id: number | null;
  discovered_at: string;
  updated_at: string;
}

export interface DiscoveryStats {
  total_repositories: number;
  total_discovered_endpoints: number;
  total_monitored_endpoints: number;
  monitoring_coverage_percent: number;
  requires_configuration_count: number;
  pending_review_count: number;
  latest_sync_at: string | null;
  recent_endpoints: DiscoveredEndpoint[];
  recent_changes: Array<{
    id: number;
    endpoint_id: number;
    repository_name: string;
    http_method: string;
    path: string;
    change_type: string;
    commit_sha: string | null;
    changed_at: string;
  }>;
}

export async function getDiscoveryStats(): Promise<DiscoveryStats> {
  const { data } = await client.get<DiscoveryStats>("/api/discovery/stats");
  return data;
}

export async function listDiscoveredEndpoints(params: {
  repository_id?: number;
  framework?: string;
  http_method?: string;
  confidence?: string;
  monitoring_status?: string;
  search?: string;
  page?: number;
  page_size?: number;
} = {}): Promise<{ items: DiscoveredEndpoint[]; total: number; page: number; page_size: number }> {
  const { data } = await client.get("/api/discovery/endpoints", { params });
  return data;
}

export async function getDiscoveredEndpoint(id: number): Promise<DiscoveredEndpoint> {
  const { data } = await client.get<DiscoveredEndpoint>(`/api/discovery/endpoints/${id}`);
  return data;
}

export async function getEndpointHistory(id: number): Promise<any[]> {
  const { data } = await client.get(`/api/discovery/endpoints/${id}/history`);
  return data;
}

export async function configureEndpoint(
  id: number,
  payload: {
    path_params?: Record<string, string>;
    query_params?: Record<string, string>;
    headers?: Record<string, string>;
    request_body?: Record<string, any>;
    expected_status_code?: number;
    authorize_unsafe_method?: boolean;
  }
): Promise<DiscoveredEndpoint> {
  const { data } = await client.patch<DiscoveredEndpoint>(`/api/discovery/endpoints/${id}/configuration`, payload);
  return data;
}

export async function testEndpointConnection(
  id: number,
  payload: {
    environment_id?: number;
    base_url?: string;
    path_params?: Record<string, string>;
    query_params?: Record<string, string>;
    headers?: Record<string, string>;
    request_body?: Record<string, any>;
    expected_status_code?: number;
    authorize_unsafe_method?: boolean;
  }
): Promise<{
  success: boolean;
  status_code: number | null;
  expected_status_code: number;
  response_time_ms: number;
  tested_url: string;
  error_message: string | null;
}> {
  const { data } = await client.post(`/api/discovery/endpoints/${id}/test`, payload);
  return data;
}

export async function createMonitorFromEndpoint(
  id: number,
  payload: {
    environment_id: number;
    monitoring_interval?: number;
    timeout?: number;
    expected_status_code?: number;
    failure_threshold?: number;
    latency_threshold_ms?: number;
    authorize_unsafe_method?: boolean;
  }
): Promise<{ monitored_api_id: number; created: boolean; name: string; url: string }> {
  const { data } = await client.post(`/api/discovery/endpoints/${id}/monitor`, payload);
  return data;
}

export async function bulkCreateMonitors(payload: {
  environment_id: number;
  endpoint_ids: number[];
  monitoring_interval?: number;
  timeout?: number;
  failure_threshold?: number;
  latency_threshold_ms?: number;
  authorize_unsafe_method?: boolean;
}): Promise<{
  created_count: number;
  already_monitored_count: number;
  failed_count: number;
  created: any[];
  already_monitored: any[];
  failed: any[];
}> {
  const { data } = await client.post("/api/discovery/bulk-monitor", payload);
  return data;
}

export async function getScanStatus(scanId: number): Promise<RepositoryScan> {
  const { data } = await client.get<RepositoryScan>(`/api/discovery/scans/${scanId}`);
  return data;
}

export async function cancelScan(scanId: number): Promise<RepositoryScan> {
  const { data } = await client.post<RepositoryScan>(`/api/discovery/scans/${scanId}/cancel`);
  return data;
}
