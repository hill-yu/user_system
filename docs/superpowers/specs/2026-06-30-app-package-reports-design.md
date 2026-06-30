# App Package Reports Design

Date: 2026-06-30

## Goal

Add an `app package` management and reporting feature to the user system.

This feature must let `super_user` users:

- create, edit, and delete app packages
- bind sites to an app package with a specified effective date
- move a site from one app package to another with historical correctness
- remove a site from an app package with a specified effective end date

This feature must also let authorized users:

- view daily revenue totals for app packages
- view app package revenue even when they do not have link permissions

The first version only needs app package daily revenue totals. It does not need app-package-level link detail.

## Confirmed Product Rules

The following rules were explicitly confirmed during brainstorming:

1. One app package can contain many sites.
2. One site can belong to at most one app package on any given day.
3. Site-to-app-package ownership must be historical, not only current-state.
4. If a site used to belong to app package A, then historical revenue during that effective period must continue to belong to A.
5. If a site is later moved to app package B, app package B only starts receiving revenue from the specified effective date forward.
6. Binding changes are effective by day, not by timestamp within the day.
7. When changing ownership, the operator can specify the effective date.
8. App package revenue is aggregated from the sites under that app package for that report date.
9. App package revenue visibility is independent from link permission visibility.
10. A user who has app package permission can see the corresponding app package daily revenue even if that user has no link permissions.
11. The first version only needs daily app package revenue totals.

## Scope

Included in this change:

- backend data model for app packages
- backend data model for app package site ownership history
- backend APIs for app package CRUD and site binding history management
- backend permission model for app package visibility
- backend app package daily report API
- frontend app package management page for `super_user`
- frontend app package permission assignment in the existing permissions page
- frontend app package daily report page

Not included in this change:

- app package link-level detail
- app package hourly report page
- app package-specific ratio configuration
- automatic sync from mid-platform for app packages
- automatic inheritance of site or link permissions from app package membership

## Data Model

## `app_packages`

Add a new table:

- `id`
- `name`
- `status`
- `note` nullable
- `created_at`
- `updated_at`

Constraints:

- `name` should be unique
- `status` defaults to `active`

Reasoning:

- this keeps the first version focused and operator-friendly
- `name` is the main business identifier
- `note` allows lightweight operator remarks without forcing a heavier schema

## `app_package_site_bindings`

Add a binding-history table:

- `id`
- `app_package_id`
- `site_id`
- `effective_start_date`
- `effective_end_date` nullable
- `created_at`
- `updated_at`

Semantics:

- one row represents that a site belongs to an app package for an inclusive date range
- `effective_end_date = null` means the binding is still active from the start date forward

Required invariants:

1. For any one `site_id`, effective date ranges must not overlap.
2. A site may have zero, one, or many historical binding rows over time.
3. On any single report date, a site can resolve to at most one app package.

Recommended database-level checks:

- `effective_end_date is null or effective_end_date >= effective_start_date`

Recommended application-level validation:

- reject any create or update that would produce overlapping date ranges for the same site

Reasoning:

- this is the minimum structure that preserves historical ownership correctly
- it matches the confirmed rule that revenue before reassignment stays with the previous app package
- it avoids rewriting historical ownership when a site moves later

## `user_app_package_permissions`

Add a new permission table:

- `id`
- `user_id`
- `app_package_id`
- `can_view`
- `created_by`
- `updated_by`
- `created_at`
- `updated_at`

Unique constraint:

- one row per `user_id + app_package_id`

Reasoning:

- app package visibility is separate from link visibility
- the requested behavior is summary visibility, not expanded link access
- existing site and link permission tables should not be overloaded with app package semantics

## Permission Model

## `super_user`

`super_user` can:

- create, update, delete app packages
- create, update, and close site binding history
- view all app packages
- assign app package permissions to users
- view all app package daily reports

## `admin` and `viewer`

`admin` and `viewer` can:

- view app packages only if they have app package permission
- view app package daily revenue only for app packages they have permission to view

They cannot:

- create, edit, or delete app packages
- alter binding history

## Interaction With Existing Site and Link Permissions

App package permission is a separate visibility path.

That means:

- a user may see app package daily totals without having link permissions
- a user may also have site or link permissions independently
- app package visibility does not automatically grant site detail pages or link detail pages

This separation is required because the requested feature is app-package-level summary visibility.

## Revenue Calculation Rules

The app package report API must aggregate revenue by:

- finding the sites whose binding history resolves to the app package on each requested `report_date`
- aggregating report data from those sites for that date

Preferred source:

1. use the same site-level reporting path that already prefers hourly-backed daily aggregation when available
2. otherwise reuse the same fallback behavior used by the current site daily reporting flow

This keeps app package totals consistent with the rest of user_system report logic.

The app package report API should return one row per:

- `app_package`
- `report_date`

Required fields per row:

- `app_package_id`
- `app_package_name`
- `report_date`
- `revenue`
- `currency`

Recommended additional fields for consistency:

- `requests`
- `responses_served`
- `impressions`
- `clicks`
- `ecpm`

Even if the first UI only displays daily revenue, returning the same core metrics as other report APIs keeps the backend contract cleaner and gives the frontend room to expand without a schema rewrite.

## Site Binding Rules

## Add Initial Binding

When binding an unbound site to an app package:

- create a new `app_package_site_bindings` row
- require `effective_start_date`
- set `effective_end_date = null` unless the operator explicitly creates a closed historical range

Validation:

- the requested range must not overlap any existing binding range for that site

## Move a Site From A to B

When moving a site from app package A to app package B with effective date `D`:

1. find the active or historical binding row from A that covers `D` or continues beyond `D`
2. close A's row at `D - 1 day`
3. create a new row for B with `effective_start_date = D`
4. leave the new row open-ended unless the operator is entering a historical closed range

This preserves:

- A owns revenue before `D`
- B owns revenue on and after `D`

## Remove Binding

When removing a site from an app package:

- require an effective removal date `D`
- close the active binding row at `D - 1 day`

After that date:

- the site becomes unbound until another binding row begins

## Delete App Package

Deleting an app package should only be allowed when:

- it has no active binding rows

Recommended operator flow:

1. close or reassign all active site bindings first
2. then delete the app package
3. delete related `user_app_package_permissions`

Historical binding rows should not be physically deleted if financial history must remain explainable.

Recommended behavior:

- soft block deletion if any historical rows still exist, or
- replace hard delete with status-based disablement

Recommended v1 choice:

- keep `app_packages` deletable only when there are no binding rows at all
- otherwise require setting status to `inactive`

Reasoning:

- this avoids orphaning historical ownership records
- it is safer for finance-related reporting

## Backend API Design

## Resource Management APIs

Add a new router family:

- `GET /api/v1/app-packages`
- `POST /api/v1/app-packages`
- `PATCH /api/v1/app-packages/{app_package_id}`

For delete behavior, prefer:

- `DELETE /api/v1/app-packages/{app_package_id}` only when no historical bindings exist
- otherwise return a validation error and instruct operators to set status `inactive`

Binding history APIs:

- `GET /api/v1/app-packages/{app_package_id}/bindings`
- `POST /api/v1/app-packages/{app_package_id}/bindings`
- `PATCH /api/v1/app-package-bindings/{binding_id}`

Recommended binding operations supported by payload:

- create a new binding row
- close an existing binding row by setting `effective_end_date`
- move a site by specifying the target app package and new effective start date

Support helper listing for current site assignment status:

- extend the existing resources bundle so each site includes:
  - current active `app_package_id` if any
  - optionally a derived current `app_package_name`

Reasoning:

- app package management and permissions can reuse the same resources payload
- operators need current-state visibility for easier binding workflows

## Permission APIs

Extend the existing permissions payload so it can include app package assignments.

Add:

- `app_package_permissions: number[]`

For v1, row-level metadata is not required if visibility is the only editable field.

Recommended endpoints:

- extend `GET /api/v1/users/{user_id}/permissions`
- extend `PUT /api/v1/users/{user_id}/permissions`

Reasoning:

- the existing permissions page already centralizes operator permission assignment
- app package visibility belongs in that same workflow

## Report API

Add:

- `GET /api/v1/reports/app-package-daily`

Query params:

- `start_date`
- `end_date`
- `app_package_id` optional
- `display_currency` optional
- `timezone` optional

Response:

- list of app package daily rows
- response-level `timezone`, matching existing report APIs

Behavior:

- `super_user`: all app packages
- non-`super_user`: only app packages in `user_app_package_permissions` with `can_view = true`

Report aggregation must use binding history effective on each `report_date`, not current membership.

## Frontend Design

## Navigation

Add new navigation items:

- `App Packages` for `super_user`
- `App Package Reports` for all roles that can access reports

Recommended routing:

- `/app-packages`
- `/reports/app-package`

This matches the existing structure:

- `/reports/account`
- `/reports/site`

## App Package Management Page

Visible only to `super_user`.

Main workflows:

1. create app package
2. rename or edit status/note
3. view current and historical site bindings
4. create a new binding for an unbound site with an effective start date
5. move a site from one app package to another with an effective start date
6. remove a site by closing its active binding with an effective end date

Recommended layout:

- app package list
- selected app package details
- active sites section
- binding history table
- bind or move form with date input

Keep the UI consistent with the existing operational style:

- dense table-based layout
- clear status and date ranges
- no decorative dashboard treatment

## Permissions Page Extension

Add an `App Packages` section to the existing permissions page.

Recommended behavior:

- show app packages as a searchable checkbox list
- allow operators to assign app package visibility independently of site permissions
- save together with the current permissions payload

Copy should make the separation explicit:

- app package permission controls app package revenue summary visibility
- site and link permissions still control site/link report visibility

## App Package Reports Page

Add a page similar in shape to the current account/site reports pages.

Recommended filters:

- date range
- app package selector
- display currency
- timezone

Recommended table columns:

- report date
- app package name
- revenue

Optional columns if API returns them:

- requests
- impressions
- ecpm

The first UI can remain revenue-focused even if the API returns richer fields.

## Audit Logging

Add audit records for:

- app package create
- app package update
- app package status change
- site binding create
- site binding close
- site move between app packages
- app package permission updates

This matches the current system emphasis on auditable management changes.

## Migration Plan

1. create `app_packages`
2. create `app_package_site_bindings`
3. create `user_app_package_permissions`
4. existing sites start with no binding rows
5. no revenue backfill is required because historical ownership only starts when operators create binding history

Important consequence:

- dates before the first binding row for a site do not belong to any app package
- app package reports only start showing revenue from the effective binding dates forward

This behavior matches the confirmed business rule.

## Known Product Tradeoff

The main complexity in this design is not storage size but operator workflow discipline.

Because ownership is historical:

- operators must choose the correct effective date
- moving a site is a finance-relevant action
- invalid overlapping ranges must be blocked strictly

This is the correct tradeoff because the business requires historical financial correctness.

## Testing Strategy

Backend tests:

- model creation and range validation
- overlapping binding rejection
- initial binding creation
- moving a site from A to B with date split
- closing a binding to make a site unbound
- app package report aggregation by historical effective date
- app package visibility without link permission
- delete or deactivate rules for app packages with historical bindings

Frontend tests:

- API client URL generation for app package report queries
- app package navigation visibility by role
- permissions payload handling for app package assignments
- binding form date handling
- report table rendering

## Acceptance Criteria

The first version is complete when:

1. `super_user` can create and edit app packages
2. `super_user` can assign a site to an app package with an effective start date
3. `super_user` can move a site from app package A to app package B with a specified effective date
4. `super_user` can close a site binding and leave the site unbound after that date
5. a site never belongs to more than one app package on the same day
6. user permissions can include app package visibility
7. a user with app package permission but no link permission can still see app package daily revenue
8. app package daily revenue uses the site ownership effective on each report date
9. revenue before reassignment remains with the old app package
10. revenue from the effective reassignment date forward belongs to the new app package
11. the feature works locally in backend tests and frontend tests

