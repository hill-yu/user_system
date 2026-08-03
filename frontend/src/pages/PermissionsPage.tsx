import { useEffect, useMemo, useState } from "react";
import { api } from "../lib/api";
import type {
  AppPackageResource,
  ManagedAccountResource,
  ManagedNodeResource,
  ManagedSiteResource,
  PermissionBundleResponse,
  SitePermissionResponse,
  UserResponse,
} from "../types/api";
import { useAuth } from "../contexts/AuthContext";

function toggleId(list: number[], id: number): number[] {
  return list.includes(id) ? list.filter((item) => item !== id) : [...list, id];
}

function buildDefaultSitePermission(siteId: number): SitePermissionResponse {
  return {
    id: -siteId,
    site_id: siteId,
    can_view: true,
    settlement_ratio: "1.0000",
    revenue_share_ratio: "1.0000",
  };
}

function normalizePermissions(permissions: PermissionBundleResponse): PermissionBundleResponse {
  const accountPermissions = permissions.account_permissions ?? [];
  const nodePermissions = permissions.node_permissions ?? [];
  const appPackagePermissions = permissions.app_package_permissions ?? [];
  const sitePermissions = permissions.site_permissions ?? [];
  const sitePermissionRows = permissions.site_permission_rows ?? [];
  const linkPermissions = permissions.link_permissions ?? [];
  const existingIds = new Set(sitePermissionRows.map((item) => item.site_id));
  const missingRows = sitePermissions
    .filter((siteId) => !existingIds.has(siteId))
    .map((siteId) => buildDefaultSitePermission(siteId));

  return {
    ...permissions,
    account_permissions: accountPermissions,
    node_permissions: nodePermissions,
    app_package_permissions: appPackagePermissions,
    site_permissions: sitePermissions,
    site_permission_rows: [...sitePermissionRows, ...missingRows],
    link_permissions: linkPermissions,
  };
}

function siteMatchesScope(site: ManagedSiteResource, permissions: PermissionBundleResponse): boolean {
  return (
    (!permissions.account_permissions.length || permissions.account_permissions.includes(site.account_id)) &&
    (!permissions.node_permissions.length || permissions.node_permissions.includes(site.node_id))
  );
}

function pruneSiteSelections(
  permissions: PermissionBundleResponse,
  sites: ManagedSiteResource[],
): PermissionBundleResponse {
  const allowedSiteIds = new Set(
    sites.filter((site) => siteMatchesScope(site, permissions)).map((site) => site.id),
  );

  return {
    ...permissions,
    site_permissions: permissions.site_permissions.filter((siteId) => allowedSiteIds.has(siteId)),
    site_permission_rows: permissions.site_permission_rows.filter((item) => allowedSiteIds.has(item.site_id)),
  };
}

function buildSavePayload(current: PermissionBundleResponse, sites: ManagedSiteResource[]) {
  const allowedSiteIds = new Set(
    sites.filter((site) => siteMatchesScope(site, current)).map((site) => site.id),
  );
  const selectedSiteIds = new Set(current.site_permissions.filter((siteId) => allowedSiteIds.has(siteId)));

  return {
    account_permissions: current.account_permissions.map((accountId) => ({ account_id: accountId })),
    node_permissions: current.node_permissions.map((nodeId) => ({ node_id: nodeId })),
    ...(current.app_package_permissions.length
      ? { app_package_permissions: current.app_package_permissions.map((appPackageId) => ({ app_package_id: appPackageId })) }
      : {}),
    site_permissions: current.site_permission_rows
      .filter((item) => selectedSiteIds.has(item.site_id))
      .map((item) => ({
        site_id: item.site_id,
        can_view: item.can_view,
        settlement_ratio: item.settlement_ratio,
        revenue_share_ratio: item.revenue_share_ratio,
      })),
  };
}

export function PermissionsPage() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState<UserResponse[]>([]);
  const [selectedUserId, setSelectedUserId] = useState<number | null>(null);
  const [permissions, setPermissions] = useState<PermissionBundleResponse | null>(null);
  const [accounts, setAccounts] = useState<ManagedAccountResource[]>([]);
  const [nodes, setNodes] = useState<ManagedNodeResource[]>([]);
  const [sites, setSites] = useState<ManagedSiteResource[]>([]);
  const [appPackages, setAppPackages] = useState<AppPackageResource[]>([]);
  const [loadingUsers, setLoadingUsers] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [saveError, setSaveError] = useState("");
  const [saveMessage, setSaveMessage] = useState("");
  const [savingKey, setSavingKey] = useState("");
  const [siteFilter, setSiteFilter] = useState("");

  const isSuperUser = currentUser?.role === "super_user";

  useEffect(() => {
    setLoadingUsers(true);
    Promise.all([api.listUsers(), api.listResources()])
      .then(([usersResult, resourcesResult]) => {
        const filteredUsers = isSuperUser
          ? usersResult.items
          : usersResult.items.filter((u) => u.parent_user_id === currentUser?.id || u.id === currentUser?.id);
        setUsers(filteredUsers);
        setAccounts(resourcesResult.accounts ?? []);
        setNodes(resourcesResult.nodes ?? []);
        setSites(resourcesResult.sites ?? []);
        setAppPackages(resourcesResult.app_packages ?? []);
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Failed to load permission resources");
      })
      .finally(() => {
        setLoadingUsers(false);
      });
  }, [currentUser?.id, isSuperUser]);

  const loadPermissions = async (userId: number) => {
    setLoading(true);
    setError("");
    setSaveError("");
    setSaveMessage("");
    try {
      const data = await api.getPermissions(userId);
      setPermissions(normalizePermissions(data));
      setSelectedUserId(userId);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load permissions");
    } finally {
      setLoading(false);
    }
  };

  const handleScopeToggle = (
    scope: "account_permissions" | "node_permissions",
    id: number,
  ) => {
    if (!permissions) return;
    const nextPermissions = pruneSiteSelections({
      ...permissions,
      [scope]: toggleId(permissions[scope], id),
    }, sites);
    setPermissions(nextPermissions);
  };

  const handleSiteToggle = (siteId: number) => {
    if (!permissions) return;
    const selected = permissions.site_permissions.includes(siteId);
    setPermissions({
      ...permissions,
      site_permissions: selected
        ? permissions.site_permissions.filter((item) => item !== siteId)
        : [...permissions.site_permissions, siteId],
      site_permission_rows: selected
        ? permissions.site_permission_rows.filter((item) => item.site_id !== siteId)
        : [...permissions.site_permission_rows, buildDefaultSitePermission(siteId)],
    });
  };

  const handleSitePermissionChange = (
    siteId: number,
    field: "can_view" | "settlement_ratio" | "revenue_share_ratio",
    value: boolean | string,
  ) => {
    if (!permissions) return;
    setPermissions({
      ...permissions,
      site_permission_rows: permissions.site_permission_rows.map((item) =>
        item.site_id === siteId ? { ...item, [field]: value } : item,
      ),
    });
  };

  const visibleSites = useMemo(() => {
    if (!permissions) {
      return [];
    }
    const keyword = siteFilter.trim().toLowerCase();
    return sites.filter((site) => {
      const matchesScope =
        siteMatchesScope(site, permissions);
      if (!matchesScope) {
        return false;
      }
      if (!keyword) {
        return true;
      }
      const haystack = `${site.id} ${site.site_name}`.toLowerCase();
      return haystack.includes(keyword);
    });
  }, [permissions, siteFilter, sites]);

  const selectedSites = useMemo(() => {
    if (!permissions) {
      return [];
    }
    const selectedIds = new Set(permissions.site_permissions);
    return visibleSites.filter((site) => selectedIds.has(site.id));
  }, [permissions, visibleSites]);

  const sitePermissionMap = useMemo(() => {
    const map = new Map<number, SitePermissionResponse>();
    permissions?.site_permission_rows.forEach((item) => {
      map.set(item.site_id, item);
    });
    return map;
  }, [permissions]);

  const handleSaveAll = async () => {
    if (!permissions || !selectedUserId) return;
    setSavingKey("all");
    setSaveError("");
    setSaveMessage("");
    try {
      const result = await api.updatePermissions(selectedUserId, buildSavePayload(permissions, sites));
      setPermissions(normalizePermissions(result));
      setSaveMessage("Saved scope and site permissions.");
    } catch (err: unknown) {
      setSaveError(err instanceof Error ? err.message : "Failed to save permissions");
    } finally {
      setSavingKey("");
    }
  };

  const handleSaveSite = async (siteId: number) => {
    if (!permissions || !selectedUserId) return;
    const permission = permissions.site_permission_rows.find((item) => item.site_id === siteId);
    if (!permission) return;
    setSavingKey(`site-${siteId}`);
    setSaveError("");
    setSaveMessage("");
    try {
      const result = await api.patchSitePermission(selectedUserId, siteId, {
        can_view: permission.can_view,
        settlement_ratio: permission.settlement_ratio,
        revenue_share_ratio: permission.revenue_share_ratio,
      });
      setPermissions(normalizePermissions(result));
      setSaveMessage(`Saved site permission ${siteId}.`);
    } catch (err: unknown) {
      setSaveError(err instanceof Error ? err.message : "Failed to save site permission");
    } finally {
      setSavingKey("");
    }
  };

  return (
    <div className="page-stack">
      <div className="page-header">
        <div>
          <h2>Permissions</h2>
          <p>Manage account, node, and site access, then apply revenue sharing directly at the site level.</p>
        </div>
      </div>

      <div className="filters-panel">
        <div className="field">
          <label className="field-label">Select User</label>
          <select
            className="field-control"
            value={selectedUserId ?? ""}
            onChange={(e) => {
              const id = Number(e.target.value);
              if (id) {
                void loadPermissions(id);
              }
            }}
            disabled={loadingUsers}
          >
            <option value="">-- choose a user --</option>
            {users.map((user) => (
              <option key={user.id} value={user.id}>
                {user.username} ({user.role})
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label className="field-label">Search Sites</label>
          <input
            className="field-control"
            value={siteFilter}
            onChange={(e) => setSiteFilter(e.target.value)}
            placeholder="Search by site id or site name"
          />
        </div>
        <div className="field">
          <label className="field-label">Visible Sites</label>
          <div className="field-control readonly-control">{visibleSites.length}</div>
        </div>
      </div>

      <div className="section-card">
        <div className="section-card-header">
          <h2>How Report Access Works</h2>
          <p>Report visibility and revenue sharing now both follow the selected site rows below.</p>
        </div>
        <div className="section-card-body">
          <dl className="meta-list">
            <div>
              <dt>Scope</dt>
              <dd>Accounts and nodes narrow the site list that can be selected for a user.</dd>
            </div>
            <div>
              <dt>Can View</dt>
              <dd>A selected site only appears in reports when its Site Permission row has Can View enabled.</dd>
            </div>
            <div>
              <dt>Settlement Ratio</dt>
              <dd>This multiplies synced revenue before it is shown to the user.</dd>
            </div>
            <div>
              <dt>Revenue Share Ratio</dt>
              <dd>This multiplies the post-settlement revenue and is the final share visible to the child user.</dd>
            </div>
          </dl>
        </div>
      </div>

      {error && <p className="login-error">{error}</p>}
      {loading && <p className="empty-note">Loading permissions...</p>}

      {permissions && (
        <>
          <div className="section-card">
            <div className="section-card-header">
              <h2>Scope Permissions</h2>
              <p>Choose account and node scope first, then tick the sites that should be granted to this user.</p>
            </div>
            <div className="section-card-body">
              <div className="permissions-grid">
                <div className="scope-card">
                  <h3>Accounts</h3>
                  {accounts.map((account) => (
                    <label key={account.id} className="checkbox-row">
                      <input
                        type="checkbox"
                        checked={permissions.account_permissions.includes(account.id)}
                        onChange={() => handleScopeToggle("account_permissions", account.id)}
                      />
                      <span>#{account.id} {account.account_name}</span>
                    </label>
                  ))}
                </div>
                <div className="scope-card">
                  <h3>Nodes</h3>
                  {nodes.map((node) => (
                    <label key={node.id} className="checkbox-row">
                      <input
                        type="checkbox"
                        checked={permissions.node_permissions.includes(node.id)}
                        onChange={() => handleScopeToggle("node_permissions", node.id)}
                      />
                      <span>#{node.id} {node.node_name}</span>
                    </label>
                  ))}
                </div>
                <div className="scope-card">
                  <h3>App Packages</h3>
                  {appPackages.map((appPackage) => (
                    <label key={appPackage.id} className="checkbox-row">
                      <input
                        type="checkbox"
                        checked={permissions.app_package_permissions.includes(appPackage.id)}
                        onChange={() =>
                          setPermissions({
                            ...permissions,
                            app_package_permissions: toggleId(permissions.app_package_permissions, appPackage.id),
                          })
                        }
                      />
                      <span>#{appPackage.id} {appPackage.package_name}</span>
                    </label>
                  ))}
                </div>
                <div className="scope-card">
                  <h3>Sites</h3>
                  {visibleSites.map((site) => (
                    <label key={site.id} className="checkbox-row">
                      <input
                        type="checkbox"
                        checked={permissions.site_permissions.includes(site.id)}
                        onChange={() => handleSiteToggle(site.id)}
                      />
                      <span>#{site.id} {site.site_name}</span>
                    </label>
                  ))}
                </div>
              </div>
              <div style={{ marginTop: 16 }}>
                <button className="primary-button" onClick={() => void handleSaveAll()} disabled={savingKey === "all"}>
                  {savingKey === "all" ? "Saving..." : "Save Scope Permissions"}
                </button>
              </div>
            </div>
          </div>

          <div className="section-card">
            <div className="section-card-header">
              <h2>Site Permissions</h2>
              <p>Only the sites checked above appear here, and each selected site can carry its own viewing and ratio rules.</p>
            </div>
            <div className="section-card-body">
              <div className="table-card">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Site</th>
                      <th>Can View</th>
                      <th>Settlement Ratio</th>
                      <th>Revenue Share Ratio</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {selectedSites.length === 0 ? (
                      <tr>
                        <td colSpan={5} className="empty-cell">No selected sites matched.</td>
                      </tr>
                    ) : (
                      selectedSites.map((site) => {
                        const permission = sitePermissionMap.get(site.id) ?? buildDefaultSitePermission(site.id);
                        return (
                          <tr key={site.id}>
                            <td>#{site.id} {site.site_name}</td>
                            <td>
                              <input
                                type="checkbox"
                                checked={permission.can_view}
                                onChange={() => handleSitePermissionChange(site.id, "can_view", !permission.can_view)}
                              />
                            </td>
                            <td>
                              <input
                                className="field-control"
                                type="number"
                                step="0.0001"
                                min="0.0001"
                                value={permission.settlement_ratio}
                                onChange={(e) => handleSitePermissionChange(site.id, "settlement_ratio", e.target.value)}
                              />
                            </td>
                            <td>
                              <input
                                className="field-control"
                                type="number"
                                step="0.0001"
                                min="0"
                                value={permission.revenue_share_ratio}
                                onChange={(e) => handleSitePermissionChange(site.id, "revenue_share_ratio", e.target.value)}
                              />
                            </td>
                            <td>
                              <button
                                className="secondary-button"
                                onClick={() => void handleSaveSite(site.id)}
                                disabled={savingKey === `site-${site.id}`}
                              >
                                {savingKey === `site-${site.id}` ? "Saving..." : "Save Row"}
                              </button>
                            </td>
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </div>
              {saveError && <p className="login-error" style={{ marginTop: 12 }}>{saveError}</p>}
              {saveMessage && <p className="success-note" style={{ marginTop: 12 }}>{saveMessage}</p>}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
