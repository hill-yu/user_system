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

export interface AppPackagePermissionUpdate {
  app_package_id: number;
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
  app_package_permissions?: AppPackagePermissionUpdate[];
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
  app_package_permissions: number[];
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
  display_currency: string;
  default_display_timezone: string;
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
  current_app_package_id: number | null;
  current_app_package_name: string | null;
  created_at: string;
  updated_at: string;
}

export interface AppPackageResource {
  id: number;
  package_name: string;
  package_code: string;
  status: string;
  is_active: boolean;
  notes: string | null;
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
  app_packages: AppPackageResource[];
}

export interface AccountCurrencyUpdateRequest {
  currency?: string;
  display_currency?: string;
}

/* ---------- Sync ---------- */
export interface SyncRunRequest {
  sync_mode: "single_day" | "date_range" | "full";
  start_date: string;
  end_date: string;
  sync_resources: boolean;
  sync_reports: boolean;
  node_ids?: number[];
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
  requests: number;
  responses_served: number;
  impressions: number;
  clicks: number;
  revenue: string;
  ecpm: string;
  share_revenue: string;
  currency: string;
  timezone: string;
  data_sources: string[];
  import_batch_ids: number[];
}

export interface AccountDailyReportRow {
  account_id: number;
  external_account_key: string;
  account_name: string;
  report_date: string;
  requests: number;
  responses_served: number;
  impressions: number;
  clicks: number;
  revenue: string;
  ecpm: string;
  share_revenue: string;
  currency: string;
  data_source?: string | null;
  import_batch_id?: number | null;
  data_sources: string[];
  import_batch_ids: number[];
}

export interface SiteDailyReportRow {
  account_id: number;
  node_id: number;
  site_id: number;
  external_account_key: string;
  node_account_key: string;
  site_name: string;
  report_date: string;
  requests: number;
  responses_served: number;
  impressions: number;
  clicks: number;
  revenue: string;
  ecpm: string;
  share_revenue: string;
  currency: string;
  data_source?: string | null;
  import_batch_id?: number | null;
  data_sources: string[];
  import_batch_ids: number[];
}

export interface AccountDailyReportListResponse {
  items: AccountDailyReportRow[];
  timezone: string;
}

export interface SiteDailyReportListResponse {
  items: SiteDailyReportRow[];
  timezone: string;
}

export interface DailyDimensionReportRow {
  account_id: number;
  account_name: string;
  site_id: number | null;
  site_name: string | null;
  report_date: string;
  ad_country_code: string;
  ad_country_name: string;
  ad_slot_id: string;
  ad_slot_name: string;
  requests: number;
  responses_served: number;
  impressions: number;
  clicks: number;
  revenue: string;
  ecpm: string;
  coverage_rate: string;
  click_through_rate: string;
  impression_rate: string;
  coverage_hours: number;
  expected_hours: number;
  is_complete: boolean;
  currency: string;
  data_source: string;
}

export interface DailyDimensionReportListResponse {
  items: DailyDimensionReportRow[];
  dimension_data_available: boolean;
  available_from: string;
}

export interface AppPackageDailyReportRow {
  app_package_id: number;
  app_package_name: string;
  app_package_code: string;
  report_date: string;
  site_count: number;
  requests: number;
  responses_served: number;
  impressions: number;
  clicks: number;
  revenue: string;
  ecpm: string;
  share_revenue: string;
  currency: string;
  data_source?: string | null;
  import_batch_id?: number | null;
  data_sources: string[];
  import_batch_ids: number[];
}

export interface AppPackageDailyReportListResponse {
  items: AppPackageDailyReportRow[];
  timezone: string;
}

export interface AppPackageCreateRequest {
  package_name: string;
  package_code: string;
  status: string;
  is_active: boolean;
  notes?: string | null;
}

export interface AppPackageBindingResponse {
  id: number;
  app_package_id: number;
  site_id: number;
  effective_start_date: string;
  effective_end_date: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface AppPackageBindingListResponse {
  items: AppPackageBindingResponse[];
}

export interface AppPackageBindingCreateRequest {
  site_id: number;
  effective_start_date: string;
  effective_end_date?: string | null;
  status: string;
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

export interface ImportSiteRowInput {
  external_site_key: string;
  report_date: string;
  requests: number;
  responses_served: number;
  impressions: number;
  clicks: number;
  revenue: string;
  source_currency: string;
  source_timezone: string;
  account_id?: number;
}

export interface ImportPreviewRequest {
  source_type: "manual" | "external_api";
  source_key: string;
  rows: ImportSiteRowInput[];
  mappings: Record<string, number>;
}

export interface ImportStagingRow {
  id: number;
  external_site_key: string;
  mapped_site_id: number | null;
  mapping_status: string;
  report_date: string;
  revenue: string;
}

export interface ImportBatch {
  id: number;
  source_type: string;
  source_key: string;
  status: string;
  created_at: string;
  confirmed_at: string | null;
}

export interface ImportPreviewResponse { batch: ImportBatch; rows: ImportStagingRow[]; }
export interface ImportBatchListResponse { items: ImportBatch[]; }
