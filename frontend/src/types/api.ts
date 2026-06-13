/* ---------- Auth ---------- */
export interface LoginRequest {
  username: string;
  password: string;
}

export interface AuthUser {
  id: number;
  username: string;
  role: "super_user" | "admin" | "viewer";
  status: string;
  parent_user_id: number | null;
  access_token?: string;
  token_type?: string;
}

export interface ChangePasswordRequest {
  current_password: string;
  new_password: string;
}

export interface ActionStatusResponse {
  status: string;
}

/* ---------- Users ---------- */
export interface UserCreateRequest {
  username: string;
  role: "super_user" | "admin" | "viewer";
  password: string;
  parent_user_id?: number | null;
}

export interface UserUpdateRequest {
  username: string;
  parent_user_id?: number | null;
}

export interface UserStatusUpdateRequest {
  status: "active" | "disabled";
}

export interface UserRoleUpdateRequest {
  role: "super_user" | "admin" | "viewer";
}

export interface UserResetPasswordRequest {
  new_password: string;
}

export interface UserResponse {
  id: number;
  username: string;
  role: string;
  status: string;
  parent_user_id: number | null;
  created_at: string;
  updated_at: string;
}

export interface UserListResponse {
  items: UserResponse[];
}

/* ---------- Permissions ---------- */
export interface AccountPermissionUpdate {
  account_id: number;
}

export interface NodePermissionUpdate {
  node_id: number;
}

export interface SitePermissionUpdate {
  site_id: number;
  can_view: boolean;
  settlement_ratio: string;
  revenue_share_ratio: string;
}

export interface LinkPermissionUpdate {
  link_id: number;
  can_view: boolean;
  settlement_ratio: string;
  revenue_share_ratio: string;
}

export interface PermissionUpdateRequest {
  account_permissions?: AccountPermissionUpdate[];
  node_permissions?: NodePermissionUpdate[];
  site_permissions?: SitePermissionUpdate[];
  link_permissions?: LinkPermissionUpdate[];
}

export interface LinkPermissionPatchRequest {
  can_view: boolean;
  settlement_ratio: string;
  revenue_share_ratio: string;
}

export interface SitePermissionPatchRequest {
  can_view: boolean;
  settlement_ratio: string;
  revenue_share_ratio: string;
}

export interface LinkPermissionResponse {
  id: number;
  link_id: number;
  can_view: boolean;
  settlement_ratio: string;
  revenue_share_ratio: string;
  created_by: number | null;
  updated_by: number | null;
  created_at: string;
  updated_at: string;
}

export interface SitePermissionResponse {
  id: number;
  site_id: number;
  can_view: boolean;
  settlement_ratio: string;
  revenue_share_ratio: string;
}

export interface PermissionBundleResponse {
  account_permissions: number[];
  node_permissions: number[];
  site_permissions: number[];
  site_permission_rows: SitePermissionResponse[];
  link_permissions: LinkPermissionResponse[];
}

export interface ManagedAccountResource {
  id: number;
  external_account_key: string;
  account_name: string;
  network_code: string | null;
  status: string;
  currency: string;
  created_at: string;
  updated_at: string;
}

export interface ManagedNodeResource {
  id: number;
  account_id: number;
  node_name: string;
  report_base_url: string;
  node_account_key: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface ManagedSiteResource {
  id: number;
  account_id: number;
  node_id: number;
  site_name: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface ManagedLinkResource {
  id: number;
  account_id: number;
  node_id: number;
  site_id: number;
  link_key: string;
  link_name: string;
  destination_url: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface ResourceBundleResponse {
  accounts: ManagedAccountResource[];
  nodes: ManagedNodeResource[];
  sites: ManagedSiteResource[];
  links: ManagedLinkResource[];
}

export interface AccountCurrencyUpdateRequest {
  currency: string;
}

/* ---------- Sync ---------- */
export interface SyncRunRequest {
  sync_mode: "single_day" | "date_range" | "full";
  start_date: string;
  end_date: string;
  sync_resources: boolean;
  sync_reports: boolean;
}

/* ---------- Control Plane OAuth ---------- */
export interface ControlPlaneOAuthApp {
  id: number;
  account_id: number;
  client_id: string;
  redirect_uri: string;
  scopes: string;
  app_status: string;
  verification_status: string;
  authorization_status: string;
  authorization_requested_at: string | null;
  authorization_completed_at: string | null;
  access_token_expires_at: string | null;
  refresh_token_updated_at: string | null;
  granted_scopes: string | null;
  refresh_token_present: boolean;
  created_at: string;
  updated_at: string;
}

export interface ControlPlaneOAuthAppListResponse {
  items: ControlPlaneOAuthApp[];
}

export interface ControlPlaneAuthorizationUrlResponse {
  authorization_url: string;
  state: string;
  state_expires_at: string;
}

export interface ControlPlaneOAuthCallbackImportRequest {
  state: string;
  code: string;
  redirect_uri?: string | null;
  callback_url?: string | null;
  scope?: string | null;
  iss?: string | null;
  downloaded_at?: string | null;
}

export interface ControlPlaneOAuthCallbackResponse {
  oauth_app_id: number;
  account_id: number;
  authorization_status: string;
  refresh_token_present: boolean;
}

export interface SyncJobResponse {
  id: number;
  triggered_by_user_id: number;
  sync_type: string;
  start_date: string | null;
  end_date: string | null;
  status: string;
  error_message: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
}

export interface SyncJobListResponse {
  items: SyncJobResponse[];
}

export interface SyncJobItemResponse {
  id: number;
  resource_type: string;
  resource_date: string | null;
  status: string;
  error_message: string | null;
  created_at: string;
}

export interface SyncJobDetailResponse extends SyncJobResponse {
  items: SyncJobItemResponse[];
}

/* ---------- Reports ---------- */
export interface OverviewReportResponse {
  account_count: number;
  site_count: number;
  link_count: number;
  responses_served: number;
  impressions: number;
  clicks: number;
  revenue: string;
  ecpm: string;
  share_revenue: string;
  currency: string;
}

export interface AccountDailyReportRow {
  account_id: number;
  external_account_key: string;
  account_name: string;
  report_date: string;
  responses_served: number;
  impressions: number;
  clicks: number;
  revenue: string;
  ecpm: string;
  share_revenue: string;
  currency: string;
}

export interface SiteDailyReportRow {
  account_id: number;
  node_id: number;
  site_id: number;
  external_account_key: string;
  node_account_key: string;
  site_name: string;
  report_date: string;
  responses_served: number;
  impressions: number;
  clicks: number;
  revenue: string;
  ecpm: string;
  share_revenue: string;
  currency: string;
}

export interface AccountDailyReportListResponse {
  items: AccountDailyReportRow[];
}

export interface SiteDailyReportListResponse {
  items: SiteDailyReportRow[];
}

/* ---------- Audit ---------- */
export interface AuditLogRead {
  id: number;
  actor_user_id: number | null;
  action_type: string;
  target_type: string;
  target_id: string;
  payload_json: string | null;
  created_at: string;
}

export interface AuditLogListResponse {
  items: AuditLogRead[];
}

export interface CurrencyInfo {
  code: string;
  name: string;
  symbol: string;
}
