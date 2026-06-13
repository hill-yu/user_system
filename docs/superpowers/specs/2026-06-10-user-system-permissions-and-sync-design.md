# User System Permissions And Sync Design

Date: 2026-06-10

## 1. Goal

Build a separate user-facing system above the current execution-node and mid-platform stack.

This user system must:

- keep its own database, separate from the mid-platform database
- let a `super_user` manually or on schedule sync raw data from the mid-platform into the user-system database
- let `admin` and `viewer` read data only from the user-system database
- support three roles:
  - `super_user`
  - `admin`
  - `viewer`
- support hierarchical permission assignment:
  - `super_user` can manage `admin` and `viewer`
  - `admin` can manage only its own `viewer` users
- support account-level, node-level, site-level, and link-level permissions
- support link-level revenue adjustment:
  - `settlement_ratio`
  - `revenue_share_ratio`
- keep raw synchronized data immutable and apply permission and rate adjustments only in the user-system query path

This design intentionally follows the business logic proven in `D:\code\adsense\adxmanager\docs`, especially:

- link-level visibility as the final permission boundary
- display-layer revenue adjustment for non-top-level users
- keeping original raw data separate from adjusted user-visible values

## 2. Scope

This is a full-scope delivery target, not an MVP cut.

The system includes:

- user authentication and session handling
- hierarchical user management
- permission assignment
- link-level settlement and share ratios
- mid-platform resource sync
- mid-platform report sync
- account, site, and link report queries
- audit logs
- sync job tracking
- frontend pages for all of the above

This design does not include:

- execution-node changes beyond exposing the raw data that the mid-platform already consumes
- moving user permission logic back into the mid-platform
- storing adjusted report values back into the mid-platform or execution nodes

## 3. System Boundaries

The final topology is:

`execution nodes -> mid-platform -> user system -> user frontend`

### 3.1 Execution Nodes

Each execution node remains responsible for:

- pulling AdX data
- using fixed proxy and fixed egress IP
- exposing `fetch.php` and `report.php`
- storing node-local raw snapshots

Execution nodes do not know about downstream business users, permissions, or display revenue ratios.

### 3.2 Mid-Platform

The mid-platform remains responsible for:

- reading node data
- aggregating platform raw data
- storing its own independent raw dataset
- exposing sync-source APIs to the user system

The mid-platform is the upstream source of truth for synchronized business data, but it is not the final read path for `admin` or `viewer`.

### 3.3 User System

The user system is a separate service with a separate database.

It is responsible for:

- syncing data from the mid-platform
- storing local copies of resources and raw report snapshots
- managing users and permissions
- applying link-level display ratios
- exposing report APIs to the user frontend

### 3.4 User Frontend

The user frontend talks only to the user-system backend.

It must not call:

- execution nodes directly
- mid-platform report APIs directly

## 4. Data Ownership And Data Flow

### 4.1 Ownership

- execution-node databases own node-local fetch results
- the mid-platform database owns platform raw aggregation data
- the user-system database owns:
  - users
  - permissions
  - audit
  - sync jobs
  - local copies of synchronized resources and reports

### 4.2 Sync Flow

The sync direction is one-way:

`mid-platform -> user system`

The sync initiator is the user system.

Only `super_user` can trigger sync jobs.

Supported sync modes:

- single day
- date range
- full resource refresh plus date-scoped report sync

### 4.3 Read Flow

After sync:

- `super_user`, `admin`, and `viewer` all read from the user-system database only
- the mid-platform is not used as a live query dependency for user report pages

## 5. Role Model

### 5.1 `super_user`

Capabilities:

- full visibility to all accounts, nodes, sites, links, and reports
- create, edit, disable, and reset `admin` users
- create, edit, disable, and reset `viewer` users
- assign permissions to any user
- configure link-level ratios for any user
- trigger sync jobs
- view all sync jobs and audit logs

Revenue view:

- sees raw revenue values by default

### 5.2 `admin`

Capabilities:

- view only data within its assigned scope
- create and manage only its own `viewer` users
- assign permissions only within its own scope
- configure link ratios only for links within its own scope
- view reports and relevant audit logs inside its own scope

Restrictions:

- cannot create or edit `super_user`
- cannot manage another `admin`
- cannot assign any permission outside its own scope

Revenue view:

- sees adjusted values according to its effective link permissions

### 5.3 `viewer`

Capabilities:

- read-only access within its assigned scope
- can view account, site, and link reports

Restrictions:

- cannot create users
- cannot assign permissions
- cannot modify ratios
- cannot trigger sync

Revenue view:

- sees adjusted values according to its effective link permissions

### 5.4 Hierarchy Rule

Each non-top-level user has a `parent_user_id`.

Hard rule:

**No child user may end up with visibility broader than its parent's effective visibility.**

This applies to:

- account permissions
- node permissions
- site permissions
- link permissions
- link-level ratios

## 6. Permission Model

### 6.1 Resource Levels

The user system supports four permission levels:

- account
- node
- site
- link

Even though permissions can be granted at higher levels, the final report query boundary for non-`super_user` users is link-level.

### 6.2 Effective Visibility

For non-`super_user` users, effective visible links are determined by:

- the user's own granted scope
- intersected with the parent user's effective scope

If a link is outside the parent's effective scope, it cannot become visible to the child even if directly assigned.

### 6.3 Link-Level Permission Record

The core permission record is `user_link_permissions`, which stores:

- `can_view`
- `settlement_ratio`
- `revenue_share_ratio`

This table is the final authority for:

- whether a non-`super_user` can see a link
- what revenue values that user sees for that link

### 6.4 Ratio Rules

For a visible link:

- `adjusted_revenue = raw_revenue * settlement_ratio`
- `share_revenue = adjusted_revenue * revenue_share_ratio`
- `ecpm` and other revenue-derived metrics are recalculated from `adjusted_revenue`

Fields that do not change with ratios:

- `responses_served`
- `impressions`
- `clicks`
- account, node, site, and link identity fields
- `report_date`

### 6.5 Invalid Or Hidden Link Rules

- if `settlement_ratio <= 0`, the link is treated as not visible for normal report display
- `revenue_share_ratio < 0` is invalid and must be rejected
- non-`super_user` users cannot store ratio configs for links outside their effective scope

## 7. User-System Database Model

### 7.1 User And Control Tables

- `users`
- `user_sessions`
- `audit_logs`
- `sync_jobs`
- `sync_job_items`

### 7.2 Resource Tables

- `managed_accounts`
- `managed_nodes`
- `managed_sites`
- `managed_links`

These are local resource copies synced from the mid-platform.

They must preserve stable upstream identity fields such as:

- `account_key`
- node key or node URL
- `site_name`
- `link_key`

while also using local surrogate primary keys for internal joins.

### 7.3 Permission Tables

- `user_account_permissions`
- `user_node_permissions`
- `user_site_permissions`
- `user_link_permissions`

`user_link_permissions` must also store:

- `settlement_ratio`
- `revenue_share_ratio`
- `created_by`
- `updated_by`

### 7.4 Raw Report Snapshot Tables

- `account_daily_reports`
- `site_daily_reports`
- `link_daily_reports`

These tables store raw synchronized snapshots from the mid-platform.

The user system must not overwrite raw revenue with adjusted user-display revenue.

Adjusted values are computed only in report query services.

## 8. Mid-Platform APIs Required By The User System

The user system needs the mid-platform to expose both resource and report sync APIs.

### 8.1 Resource APIs

- `GET /api/v1/operator/mid-platform/resources/accounts`
- `GET /api/v1/operator/mid-platform/resources/nodes`
- `GET /api/v1/operator/mid-platform/resources/sites`
- `GET /api/v1/operator/mid-platform/resources/links`

These APIs must return raw resource metadata with stable identifiers.

### 8.2 Report APIs

- `GET /api/v1/operator/mid-platform/reports/account-daily`
- `GET /api/v1/operator/mid-platform/reports/site-daily`
- `GET /api/v1/operator/mid-platform/reports/link-daily`

The existing `account-daily` and `site-daily` APIs are not sufficient for the requested user system because link-level permission and ratio logic requires `link-daily`.

### 8.3 API Principles

Mid-platform sync APIs must:

- return raw values only
- not apply any user permission logic
- support single-day and date-range pulls
- return stable upstream identifiers for upsert matching

## 9. User-System Internal APIs

### 9.1 Auth

- `POST /api/v1/auth/login`
- `POST /api/v1/auth/logout`
- `GET /api/v1/auth/me`
- `POST /api/v1/auth/change-password`

### 9.2 User Management

- `GET /api/v1/users`
- `GET /api/v1/users/{user_id}`
- `POST /api/v1/users`
- `PUT /api/v1/users/{user_id}`
- `PATCH /api/v1/users/{user_id}/status`
- `PATCH /api/v1/users/{user_id}/role`
- `POST /api/v1/users/{user_id}/reset-password`

### 9.3 Permission And Ratio Management

- `GET /api/v1/users/{user_id}/permissions`
- `PUT /api/v1/users/{user_id}/permissions`
- `PATCH /api/v1/users/{user_id}/link-permissions/{link_id}`

The permission payload must cover:

- account permissions
- node permissions
- site permissions
- link permissions
- `settlement_ratio`
- `revenue_share_ratio`

### 9.4 Sync

- `POST /api/v1/sync/run`
- `GET /api/v1/sync/jobs`
- `GET /api/v1/sync/jobs/{job_id}`

Only `super_user` can trigger sync.

### 9.5 Reports

- `GET /api/v1/reports/overview`
- `GET /api/v1/reports/account-daily`
- `GET /api/v1/reports/site-daily`
- `GET /api/v1/reports/link-daily`

### 9.6 Audit

- `GET /api/v1/audit-logs`

## 10. Sync Semantics

### 10.1 Supported Modes

- `single_day`
- `date_range`
- `full`

### 10.2 Required Ordering

Sync must run in this order:

1. accounts
2. nodes
3. sites
4. links
5. account daily reports
6. site daily reports
7. link daily reports

### 10.3 Upsert Strategy

Repeated syncs must update existing records rather than create duplicates.

This is required for:

- replaying failed syncs
- correcting upstream source data
- historical backfill

### 10.4 Sync Job States

Recommended states:

- `pending`
- `running`
- `success`
- `failed`
- `partial_failed`

### 10.5 Failure Rules

- if resource sync fails, report sync must not continue
- if part of report sync fails, already-synced successful parts remain stored
- range sync must preserve per-day and per-resource sub-results in `sync_job_items`

## 11. Report Query Semantics

### 11.1 Super User Queries

`super_user` may read raw report aggregations directly from the synchronized local raw tables.

### 11.2 Admin And Viewer Queries

For `admin` and `viewer`, account-level and site-level report results must not simply reuse raw pre-aggregated account or site totals.

Instead, they must be derived from:

1. the effective visible link set
2. raw `link_daily_reports`
3. per-link ratio application
4. upward aggregation into site and account results

This mirrors the old `adxmanager` logic and is required to avoid leaking raw totals outside permitted link scope.

### 11.3 Display Fields

Suggested returned fields:

Raw traffic fields:

- `responses_served`
- `impressions`
- `clicks`

Adjusted revenue fields:

- `revenue`
- `ecpm`
- `share_revenue`

The system must document clearly that for non-`super_user` roles, `revenue` is a display-adjusted value, not the upstream raw value.

## 12. Frontend Scope

The user frontend must include:

- login page
- dashboard
- user management page
- permission and ratio configuration page
- sync jobs page
- audit logs page
- account daily report page
- site daily report page
- link daily report page

The permission page must support:

- searching large link sets
- editing visibility and ratios in one workflow
- preserving edits while filtered

## 13. Audit Requirements

The system must audit at least:

- user creation
- user status changes
- role changes
- permission changes
- ratio changes
- sync triggers
- sync failures
- report export actions if export is later enabled

Audit logs must be queryable in the user system.

## 14. Security Requirements

- the user system authenticates users independently of the mid-platform
- passwords are stored only as hashes
- permission changes take effect immediately
- report access always goes through backend permission filtering
- no frontend-only permission enforcement is acceptable
- only `super_user` can trigger sync jobs

## 15. Acceptance Criteria

The design is complete only when all of the following are true:

1. the user-system database is fully separate from the mid-platform database
2. `super_user`, `admin`, and `viewer` can log in
3. `super_user` can create and manage `admin` and `viewer`
4. `admin` can create and manage only its own `viewer`
5. account, node, site, and link permissions can be assigned
6. link-level `settlement_ratio` and `revenue_share_ratio` can be configured
7. the user system can sync resources plus account, site, and link daily reports from the mid-platform
8. non-`super_user` users only see data inside their effective link scope
9. non-`super_user` revenue values are adjusted according to configured ratios
10. all management, permission, ratio, and sync actions are auditable

## 16. Implementation Notes

This project should be implemented as one complete feature set, but internally it should still be built in modules:

1. mid-platform sync-source APIs
2. user-system backend foundation
3. resource, user, permission, and report models
4. sync engine
5. permission-aware report query services
6. frontend management and reporting UI

This is an implementation order, not a phased release plan.
