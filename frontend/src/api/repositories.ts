import client from "./client";

export interface Repository {
  id: number;
  user_id: number;
  installation_id: number | null;
  github_repo_id: number | null;
  owner: string;
  name: string;
  full_name: string;
  html_url: string;
  visibility: string;
  default_branch: string;
  selected_branch: string;
  backend_directory: string;
  language: string | null;
  detected_framework: string | null;
  sync_enabled: boolean;
  sync_status: string;
  auto_monitor_policy: Record<string, any> | null;
  notification_prefs: Record<string, any> | null;
  latest_source_commit: string | null;
  last_scanned_commit: string | null;
  last_scan_at: string | null;
  discovered_count: number;
  monitored_count: number;
  pending_review_count: number;
  latest_scan_status: string | null;
  created_at: string;
  updated_at: string;
}

export interface RepositoryScan {
  id: number;
  repository_id: number;
  branch: string;
  commit_sha: string | null;
  status: "QUEUED" | "RUNNING" | "COMPLETED" | "PARTIAL" | "FAILED" | "CANCELLED";
  trigger_type: string;
  detected_framework: string | null;
  files_inspected: number;
  endpoints_discovered: number;
  new_count: number;
  modified_count: number;
  removed_count: number;
  warnings: string[] | null;
  suggested_urls: Array<{ url: string; source: string }> | null;
  error_message: string | null;
  started_at: string;
  completed_at: string | null;
}

export interface DeploymentEnvironment {
  id: number;
  repository_id: number;
  name: "development" | "staging" | "production";
  base_url: string;
  confirmed_commit: string | null;
  is_confirmed: boolean;
  auth_type: "none" | "bearer" | "api_key" | "basic" | "custom";
  has_auth_config: boolean;
  monitoring_preferences: Record<string, any> | null;
  created_at: string;
  updated_at: string;
}

export interface GitHubIntegrationStatus {
  github_app_configured: boolean;
  github_app_slug: string | null;
  installations: Array<{
    id: number;
    installation_id: number;
    account_login: string;
    account_type: string;
    status: string;
  }>;
}

export async function listRepositories(): Promise<Repository[]> {
  const { data } = await client.get<Repository[]>("/api/repositories");
  return data;
}

export async function getRepository(id: number): Promise<Repository> {
  const { data } = await client.get<Repository>(`/api/repositories/${id}`);
  return data;
}

export async function importPublicRepository(payload: {
  url: string;
  branch?: string;
  backend_directory?: string;
  auto_scan?: boolean;
}): Promise<Repository> {
  const { data } = await client.post<Repository>("/api/repositories/import", payload);
  return data;
}

export async function connectPrivateRepository(payload: {
  installation_id: number;
  github_repo_id: number;
  owner: string;
  name: string;
  branch?: string;
  backend_directory?: string;
  auto_scan?: boolean;
}): Promise<Repository> {
  const { data } = await client.post<Repository>("/api/repositories/connect-private", payload);
  return data;
}

export async function updateRepository(
  id: number,
  payload: Partial<{
    selected_branch: string;
    backend_directory: string;
    sync_enabled: boolean;
    auto_monitor_policy: Record<string, any>;
    notification_prefs: Record<string, any>;
  }>
): Promise<Repository> {
  const { data } = await client.patch<Repository>(`/api/repositories/${id}`, payload);
  return data;
}

export async function disconnectRepository(id: number): Promise<void> {
  await client.delete(`/api/repositories/${id}`);
}

export async function listRepositoryBranches(id: number): Promise<Array<{ name: string; sha: string | null }>> {
  const { data } = await client.get(`/api/repositories/${id}/branches`);
  return data;
}

export async function triggerRepositoryScan(
  id: number,
  payload: {
    branch?: string;
    backend_directory?: string;
    use_ai_fallback?: boolean;
    ai_opt_in_confirmed?: boolean;
    deployed_openapi_url?: string;
  } = {}
): Promise<RepositoryScan> {
  const { data } = await client.post<RepositoryScan>(`/api/repositories/${id}/scan`, payload);
  return data;
}

export async function listRepositoryScans(id: number): Promise<RepositoryScan[]> {
  const { data } = await client.get<RepositoryScan[]>(`/api/repositories/${id}/scans`);
  return data;
}

export async function listEnvironments(repoId: number): Promise<DeploymentEnvironment[]> {
  const { data } = await client.get<DeploymentEnvironment[]>(`/api/repositories/${repoId}/environments`);
  return data;
}

export async function upsertEnvironment(
  repoId: number,
  payload: {
    name: "development" | "staging" | "production";
    base_url: string;
    auth_type?: "none" | "bearer" | "api_key" | "basic" | "custom";
    auth_config?: Record<string, string>;
    is_confirmed?: boolean;
    confirmed_commit?: string;
  }
): Promise<DeploymentEnvironment> {
  const { data } = await client.post<DeploymentEnvironment>(`/api/repositories/${repoId}/environments`, payload);
  return data;
}

export async function listRepositoryChanges(repoId: number): Promise<any[]> {
  const { data } = await client.get(`/api/repositories/${repoId}/changes`);
  return data;
}

export async function getGitHubIntegrationStatus(): Promise<GitHubIntegrationStatus> {
  const { data } = await client.get<GitHubIntegrationStatus>("/api/integrations/github/status");
  return data;
}

export async function getGitHubInstallUrl(): Promise<{ install_url: string; state: string }> {
  const { data } = await client.get("/api/integrations/github/install");
  return data;
}

export async function listInstallationRepos(installationId?: number): Promise<{ installation_id?: number; repositories: any[] }> {
  const { data } = await client.get("/api/integrations/github/repositories", {
    params: installationId ? { installation_id: installationId } : undefined,
  });
  return data;
}
