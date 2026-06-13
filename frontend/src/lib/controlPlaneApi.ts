import type {
  ControlPlaneAuthorizationUrlResponse,
  ControlPlaneOAuthAppListResponse,
  ControlPlaneOAuthCallbackImportRequest,
  ControlPlaneOAuthCallbackResponse,
} from "../types/api";

function resolveControlPlaneBaseUrl(): string {
  const configuredBaseUrl = (import.meta.env.VITE_CONTROL_PLANE_API_BASE_URL as string | undefined)?.replace(/\/$/, "");
  if (configuredBaseUrl) {
    return configuredBaseUrl;
  }
  if (typeof window === "undefined") {
    return "http://127.0.0.1:8000";
  }
  const { hostname } = window.location;
  if (hostname === "localhost" || hostname === "127.0.0.1") {
    return "http://127.0.0.1:8000";
  }
  return `${window.location.origin}`;
}

const CONTROL_PLANE_BASE_URL = resolveControlPlaneBaseUrl();

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init?.headers as Record<string, string> | undefined ?? {}),
  };
  const response = await fetch(`${CONTROL_PLANE_BASE_URL}${path}`, { ...init, headers });
  if (!response.ok) {
    let detail = "";
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") {
        detail = body.detail;
      }
    } catch {
      detail = "";
    }
    throw new Error(detail || response.statusText);
  }
  return (await response.json()) as T;
}

export const controlPlaneApi = {
  listOAuthApps: () => request<ControlPlaneOAuthAppListResponse>("/api/v1/operator/oauth-apps"),
  generateAuthorizationUrl: (oauthAppId: number) =>
    request<ControlPlaneAuthorizationUrlResponse>(`/api/v1/operator/oauth-apps/${oauthAppId}/authorization-url`, {
      method: "POST",
    }),
  importCallbackJson: (payload: ControlPlaneOAuthCallbackImportRequest) =>
    request<ControlPlaneOAuthCallbackResponse>("/api/v1/operator/oauth-apps/import-callback-json", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
