import type {
  ActionStatusResponse,
  CurrencyInfo,
  AccountDailyReportListResponse,
  AccountCurrencyUpdateRequest,
  AppPackageBindingCreateRequest,
  AppPackageBindingListResponse,
  AppPackageCreateRequest,
  AppPackageDailyReportListResponse,
  AppPackageResource,
  AuditLogListResponse,
  AuthUser,
  ChangePasswordRequest,
  LinkPermissionPatchRequest,
  SitePermissionPatchRequest,
  LoginRequest,
  ManagedAccountResource,
  ResourceBundleResponse,
  OverviewReportResponse,
  PermissionBundleResponse,
  PermissionUpdateRequest,
  SiteDailyReportListResponse,
  DailyDimensionReportListResponse,
  SyncJobDetailResponse,
  SyncJobListResponse,
  SyncJobResponse,
  SyncRunRequest,
  UserCreateRequest,
  UserListResponse,
  UserResetPasswordRequest,
  UserResponse,
  UserRoleUpdateRequest,
  UserStatusUpdateRequest,
  UserUpdateRequest,
  ImportPreviewRequest,
  ImportPreviewResponse,
  ImportBatch,
  ImportBatchListResponse,
} from "../types/api";

export interface ApiError extends Error {
  status?: number;
  detail?: string;
}

function resolveHostedBasePath(pathname: string): string {
  const configuredBasePath = (import.meta.env.BASE_URL as string | undefined)?.replace(/\/$/, "");
  if (configuredBasePath && configuredBasePath !== "") {
    return configuredBasePath;
  }

  const [firstSegment] = pathname.split("/").filter(Boolean);
  return firstSegment ? `/${firstSegment}` : "";
}

function resolveApiBaseUrl(): string {
  const configuredBaseUrl = (import.meta.env.VITE_USER_SYSTEM_API_BASE_URL as string | undefined)?.replace(/\/$/, "");
  if (configuredBaseUrl) {
    return configuredBaseUrl;
  }
  if (typeof window === "undefined") {
    return "http://127.0.0.1:8001";
  }
  const { hostname, origin } = window.location;
  if (hostname === "localhost" || hostname === "127.0.0.1") {
    return "http://127.0.0.1:8001";
  }
  return `${origin}${resolveHostedBasePath(window.location.pathname)}`;
}

const API_BASE_URL = resolveApiBaseUrl();

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = localStorage.getItem("user_system_token");
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init?.headers as Record<string, string> | undefined ?? {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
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
    const error = new Error(detail || response.statusText) as ApiError;
    error.status = response.status;
    error.detail = detail || response.statusText;
    if (response.status === 401) {
      localStorage.removeItem("user_system_token");
      localStorage.removeItem("user_system_user");
    }
    throw error;
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

function buildDateRangeParams(
  startDate: string,
  endDate: string,
  extra?: Record<string, string | number | null | undefined>,
): URLSearchParams {
  const params = new URLSearchParams();
  params.set("start_date", startDate);
  params.set("end_date", endDate);
  Object.entries(extra ?? {}).forEach(([key, value]) => {
    if (value !== null && value !== undefined && value !== "") {
      params.set(key, String(value));
    }
  });
  return params;
}

export const api = {
  /* Auth */
  login: (payload: LoginRequest) =>
    request<AuthUser>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  logout: () =>
    request<ActionStatusResponse>("/api/v1/auth/logout", {
      method: "POST",
    }),
  getMe: () => request<AuthUser>("/api/v1/auth/me"),
  changePassword: (payload: ChangePasswordRequest) =>
    request<ActionStatusResponse>("/api/v1/auth/change-password", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  requestPasswordReset: (payload: { username: string }) =>
    request<ActionStatusResponse>("/api/v1/auth/request-password-reset", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  /* Users */
  listUsers: () => request<UserListResponse>("/api/v1/users"),
  getUser: (userId: number) => request<UserResponse>(`/api/v1/users/${userId}`),
  createUser: (payload: UserCreateRequest) =>
    request<UserResponse>("/api/v1/users", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateUser: (userId: number, payload: UserUpdateRequest) =>
    request<UserResponse>(`/api/v1/users/${userId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  updateUserStatus: (userId: number, payload: UserStatusUpdateRequest) =>
    request<UserResponse>(`/api/v1/users/${userId}/status`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  updateUserRole: (userId: number, payload: UserRoleUpdateRequest) =>
    request<UserResponse>(`/api/v1/users/${userId}/role`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  resetUserPassword: (userId: number, payload: UserResetPasswordRequest) =>
    request<ActionStatusResponse>(`/api/v1/users/${userId}/reset-password`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  /* Permissions */
  getPermissions: (userId: number) =>
    request<PermissionBundleResponse>(`/api/v1/users/${userId}/permissions`),
  listResources: () => request<ResourceBundleResponse>("/api/v1/resources"),
  listAppPackages: () => request<{ items: AppPackageResource[] }>("/api/v1/app-packages"),
  createAppPackage: (payload: AppPackageCreateRequest) =>
    request<AppPackageResource>("/api/v1/app-packages", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateAppPackage: (appPackageId: number, payload: AppPackageCreateRequest) =>
    request<AppPackageResource>(`/api/v1/app-packages/${appPackageId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  listAppPackageBindings: (appPackageId?: number | null, siteId?: number | null) =>
    request<AppPackageBindingListResponse>(
      `/api/v1/app-packages/bindings?${new URLSearchParams(
        Object.fromEntries(
          Object.entries({
            ...(appPackageId ? { app_package_id: String(appPackageId) } : {}),
            ...(siteId ? { site_id: String(siteId) } : {}),
          }).filter(([, value]) => value !== ""),
        ),
      )}`,
    ),
  createAppPackageBinding: (appPackageId: number, payload: AppPackageBindingCreateRequest) =>
    request(`/api/v1/app-packages/${appPackageId}/bindings`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateAppPackageBinding: (bindingId: number, payload: Omit<AppPackageBindingCreateRequest, "site_id">) =>
    request(`/api/v1/app-packages/bindings/${bindingId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteAppPackageBinding: (bindingId: number) =>
    request<void>(`/api/v1/app-packages/bindings/${bindingId}`, {
      method: "DELETE",
    }),
  updateAccountCurrency: (accountId: number, payload: AccountCurrencyUpdateRequest) =>
    request<ManagedAccountResource>(`/api/v1/resources/accounts/${accountId}/currency`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  updatePermissions: (userId: number, payload: PermissionUpdateRequest) =>
    request<PermissionBundleResponse>(`/api/v1/users/${userId}/permissions`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  patchLinkPermission: (userId: number, linkId: number, payload: LinkPermissionPatchRequest) =>
    request<PermissionBundleResponse>(`/api/v1/users/${userId}/link-permissions/${linkId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  patchSitePermission: (userId: number, siteId: number, payload: SitePermissionPatchRequest) =>
    request<PermissionBundleResponse>(`/api/v1/users/${userId}/site-permissions/${siteId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  /* Sync */
  runSync: (payload: SyncRunRequest) =>
    request<SyncJobResponse>("/api/v1/sync/run", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listSyncJobs: () => request<SyncJobListResponse>("/api/v1/sync/jobs"),
  getSyncJob: (jobId: number) => request<SyncJobDetailResponse>(`/api/v1/sync/jobs/${jobId}`),

  /* Imports */
  previewImport: (payload: ImportPreviewRequest) => request<ImportPreviewResponse>("/api/v1/imports/preview", { method: "POST", body: JSON.stringify(payload) }),
  confirmImport: (batchId: number) => request<ImportBatch>(`/api/v1/imports/${batchId}/confirm`, { method: "POST" }),
  revertImport: (batchId: number) => request<ImportBatch>(`/api/v1/imports/${batchId}/revert`, { method: "POST" }),
  listImportHistory: () => request<ImportBatchListResponse>("/api/v1/imports/history"),

  /* Reports */
  getOverviewReport: (
    startDate: string,
    endDate: string,
    displayCurrency?: string | null,
    timezone?: string | null,
  ) =>
    request<OverviewReportResponse>(
      `/api/v1/reports/overview?${buildDateRangeParams(startDate, endDate, {
        display_currency: displayCurrency,
        timezone,
      })}`,
    ),
  listAccountDailyReports: (
    startDate: string,
    endDate: string,
    accountId?: number | null,
    displayCurrency?: string | null,
    timezone?: string | null,
  ) =>
    request<AccountDailyReportListResponse>(
      `/api/v1/reports/account-daily?${buildDateRangeParams(startDate, endDate, {
        account_id: accountId,
        display_currency: displayCurrency,
        timezone,
      })}`,
    ),
  listSiteDailyReports: (
    startDate: string,
    endDate: string,
    accountId?: number | null,
    siteId?: number | null,
    displayCurrency?: string | null,
    timezone?: string | null,
  ) =>
    request<SiteDailyReportListResponse>(
      `/api/v1/reports/site-daily?${buildDateRangeParams(startDate, endDate, {
        account_id: accountId,
        site_id: siteId,
        display_currency: displayCurrency,
        timezone,
      })}`,
    ),
  listAccountDailyDimensions: (
    startDate: string,
    endDate: string,
    accountId?: number | null,
    adCountryCode?: string | null,
    adSlotId?: string | null,
  ) =>
    request<DailyDimensionReportListResponse>(
      `/api/v1/reports/account-daily-dimensions?${buildDateRangeParams(startDate, endDate, {
        account_id: accountId,
        ad_country_code: adCountryCode,
        ad_slot_id: adSlotId,
      })}`,
    ),
  listSiteDailyDimensions: (
    startDate: string,
    endDate: string,
    accountId?: number | null,
    siteId?: number | null,
    adCountryCode?: string | null,
    adSlotId?: string | null,
  ) =>
    request<DailyDimensionReportListResponse>(
      `/api/v1/reports/site-daily-dimensions?${buildDateRangeParams(startDate, endDate, {
        account_id: accountId,
        site_id: siteId,
        ad_country_code: adCountryCode,
        ad_slot_id: adSlotId,
      })}`,
    ),
  listAppPackageDailyReports: (
    startDate: string,
    endDate: string,
    appPackageId?: number | null,
    displayCurrency?: string | null,
    timezone?: string | null,
  ) =>
    request<AppPackageDailyReportListResponse>(
      `/api/v1/reports/app-package-daily?${buildDateRangeParams(startDate, endDate, {
        app_package_id: appPackageId,
        display_currency: displayCurrency,
        timezone,
      })}`,
    ),

  /* Audit */
  listCurrencies: () => request<CurrencyInfo[]>("/api/v1/resources/currencies"),

  listAuditLogs: () => request<AuditLogListResponse>("/api/v1/audit-logs"),
};
