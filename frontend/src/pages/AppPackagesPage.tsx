import { useEffect, useMemo, useState } from "react";
import { api } from "../lib/api";
import type {
  AppPackageBindingResponse,
  AppPackageResource,
  ManagedSiteResource,
} from "../types/api";

const defaultPackageForm = {
  package_name: "",
  package_code: "",
  status: "active",
  is_active: true,
  notes: "",
};

const defaultBindingForm = {
  app_package_id: "",
  site_id: "",
  effective_start_date: "",
  effective_end_date: "",
  status: "active",
};

export function AppPackagesPage() {
  const [appPackages, setAppPackages] = useState<AppPackageResource[]>([]);
  const [sites, setSites] = useState<ManagedSiteResource[]>([]);
  const [bindings, setBindings] = useState<AppPackageBindingResponse[]>([]);
  const [packageForm, setPackageForm] = useState(defaultPackageForm);
  const [bindingForm, setBindingForm] = useState(defaultBindingForm);
  const [editingPackageId, setEditingPackageId] = useState<number | null>(null);
  const [editingBindingId, setEditingBindingId] = useState<number | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const [resources, packageResult, bindingResult] = await Promise.all([
        api.listResources(),
        api.listAppPackages(),
        api.listAppPackageBindings(),
      ]);
      setSites(resources.sites ?? []);
      setAppPackages(packageResult.items ?? []);
      setBindings(bindingResult.items ?? []);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load app packages");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const appPackageMap = useMemo(() => new Map(appPackages.map((item) => [item.id, item])), [appPackages]);
  const siteMap = useMemo(() => new Map(sites.map((item) => [item.id, item])), [sites]);

  const handleSavePackage = async () => {
    setError("");
    setMessage("");
    try {
      if (editingPackageId) {
        await api.updateAppPackage(editingPackageId, packageForm);
        setMessage("App package updated.");
      } else {
        await api.createAppPackage(packageForm);
        setMessage("App package created.");
      }
      setPackageForm(defaultPackageForm);
      setEditingPackageId(null);
      await load();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save app package");
    }
  };

  const handleSaveBinding = async () => {
    if (!bindingForm.app_package_id || !bindingForm.site_id || !bindingForm.effective_start_date) {
      setError("Package, site, and effective start date are required.");
      return;
    }
    setError("");
    setMessage("");
    try {
      if (editingBindingId) {
        await api.updateAppPackageBinding(editingBindingId, {
          effective_start_date: bindingForm.effective_start_date,
          effective_end_date: bindingForm.effective_end_date || null,
          status: bindingForm.status,
        });
        setMessage("Binding updated.");
      } else {
        await api.createAppPackageBinding(Number(bindingForm.app_package_id), {
          site_id: Number(bindingForm.site_id),
          effective_start_date: bindingForm.effective_start_date,
          effective_end_date: bindingForm.effective_end_date || null,
          status: bindingForm.status,
        });
        setMessage("Binding created.");
      }
      setBindingForm(defaultBindingForm);
      setEditingBindingId(null);
      await load();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save binding");
    }
  };

  const handleDeleteBinding = async (bindingId: number) => {
    setError("");
    setMessage("");
    try {
      await api.deleteAppPackageBinding(bindingId);
      setMessage("Binding deleted.");
      if (editingBindingId === bindingId) {
        setEditingBindingId(null);
        setBindingForm(defaultBindingForm);
      }
      await load();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to delete binding");
    }
  };

  return (
    <div className="page-stack">
      <div className="page-header">
        <div>
          <h2>App Packages</h2>
          <p>Manage app packages and day-effective site ownership history.</p>
        </div>
      </div>

      {error && <p className="login-error">{error}</p>}
      {message && <p className="success-note">{message}</p>}
      {loading && <p className="empty-note">Loading app package data...</p>}

      <div className="section-card">
        <div className="section-card-header">
          <h2>Package Editor</h2>
          <p>Create a package or update the selected package identity.</p>
        </div>
        <div className="section-card-body">
          <div className="filters-panel">
            <div className="field">
              <label className="field-label">Package Name</label>
              <input
                className="field-control"
                value={packageForm.package_name}
                onChange={(e) => setPackageForm({ ...packageForm, package_name: e.target.value })}
              />
            </div>
            <div className="field">
              <label className="field-label">Package Code</label>
              <input
                className="field-control"
                value={packageForm.package_code}
                onChange={(e) => setPackageForm({ ...packageForm, package_code: e.target.value })}
              />
            </div>
            <div className="field">
              <label className="field-label">Status</label>
              <select
                className="field-control"
                value={packageForm.status}
                onChange={(e) => setPackageForm({ ...packageForm, status: e.target.value })}
              >
                <option value="active">active</option>
                <option value="inactive">inactive</option>
              </select>
            </div>
            <div className="field">
              <label className="field-label">Notes</label>
              <input
                className="field-control"
                value={packageForm.notes}
                onChange={(e) => setPackageForm({ ...packageForm, notes: e.target.value })}
              />
            </div>
            <div className="field">
              <label className="checkbox-row" style={{ marginTop: 28 }}>
                <input
                  type="checkbox"
                  checked={packageForm.is_active}
                  onChange={(e) => setPackageForm({ ...packageForm, is_active: e.target.checked })}
                />
                <span>Active</span>
              </label>
            </div>
          </div>
          <div style={{ display: "flex", gap: 12 }}>
            <button className="primary-button" onClick={() => void handleSavePackage()}>
              {editingPackageId ? "Update Package" : "Create Package"}
            </button>
            {editingPackageId && (
              <button
                className="secondary-button"
                onClick={() => {
                  setEditingPackageId(null);
                  setPackageForm(defaultPackageForm);
                }}
              >
                Cancel Edit
              </button>
            )}
          </div>
        </div>
      </div>

      <div className="section-card">
        <div className="section-card-header">
          <h2>Site Binding Editor</h2>
          <p>Each row is a day-effective ownership period for one site.</p>
        </div>
        <div className="section-card-body">
          <div className="filters-panel">
            <div className="field">
              <label className="field-label">App Package</label>
              <select
                className="field-control"
                value={bindingForm.app_package_id}
                onChange={(e) => setBindingForm({ ...bindingForm, app_package_id: e.target.value })}
                disabled={editingBindingId !== null}
              >
                <option value="">Select package</option>
                {appPackages.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.package_name}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label className="field-label">Site</label>
              <select
                className="field-control"
                value={bindingForm.site_id}
                onChange={(e) => setBindingForm({ ...bindingForm, site_id: e.target.value })}
                disabled={editingBindingId !== null}
              >
                <option value="">Select site</option>
                {sites.map((item) => (
                  <option key={item.id} value={item.id}>
                    #{item.id} {item.site_name}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label className="field-label">Start Date</label>
              <input
                className="field-control"
                type="date"
                value={bindingForm.effective_start_date}
                onChange={(e) => setBindingForm({ ...bindingForm, effective_start_date: e.target.value })}
              />
            </div>
            <div className="field">
              <label className="field-label">End Date</label>
              <input
                className="field-control"
                type="date"
                value={bindingForm.effective_end_date}
                onChange={(e) => setBindingForm({ ...bindingForm, effective_end_date: e.target.value })}
              />
            </div>
            <div className="field">
              <label className="field-label">Status</label>
              <select
                className="field-control"
                value={bindingForm.status}
                onChange={(e) => setBindingForm({ ...bindingForm, status: e.target.value })}
              >
                <option value="active">active</option>
                <option value="inactive">inactive</option>
              </select>
            </div>
          </div>
          <div style={{ display: "flex", gap: 12 }}>
            <button className="primary-button" onClick={() => void handleSaveBinding()}>
              {editingBindingId ? "Update Binding" : "Create Binding"}
            </button>
            {editingBindingId && (
              <button
                className="secondary-button"
                onClick={() => {
                  setEditingBindingId(null);
                  setBindingForm(defaultBindingForm);
                }}
              >
                Cancel Edit
              </button>
            )}
          </div>
        </div>
      </div>

      <div className="table-card">
        <table className="data-table">
          <thead>
            <tr>
              <th>Package</th>
              <th>Code</th>
              <th>Site</th>
              <th>Start</th>
              <th>End</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {bindings.length === 0 ? (
              <tr>
                <td colSpan={7} className="empty-cell">No bindings yet.</td>
              </tr>
            ) : (
              bindings.map((binding) => (
                <tr key={binding.id}>
                  <td>{appPackageMap.get(binding.app_package_id)?.package_name ?? binding.app_package_id}</td>
                  <td>{appPackageMap.get(binding.app_package_id)?.package_code ?? "-"}</td>
                  <td>{siteMap.get(binding.site_id)?.site_name ?? `#${binding.site_id}`}</td>
                  <td>{binding.effective_start_date}</td>
                  <td>{binding.effective_end_date ?? "-"}</td>
                  <td>{binding.status}</td>
                  <td>
                    <div style={{ display: "flex", gap: 8 }}>
                      <button
                        className="secondary-button"
                        onClick={() => {
                          setEditingBindingId(binding.id);
                          setBindingForm({
                            app_package_id: String(binding.app_package_id),
                            site_id: String(binding.site_id),
                            effective_start_date: binding.effective_start_date,
                            effective_end_date: binding.effective_end_date ?? "",
                            status: binding.status,
                          });
                        }}
                      >
                        Edit
                      </button>
                      <button className="secondary-button" onClick={() => void handleDeleteBinding(binding.id)}>
                        Delete
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="table-card">
        <table className="data-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Name</th>
              <th>Code</th>
              <th>Status</th>
              <th>Active</th>
              <th>Notes</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {appPackages.length === 0 ? (
              <tr>
                <td colSpan={7} className="empty-cell">No app packages yet.</td>
              </tr>
            ) : (
              appPackages.map((item) => (
                <tr key={item.id}>
                  <td>{item.id}</td>
                  <td>{item.package_name}</td>
                  <td>{item.package_code}</td>
                  <td>{item.status}</td>
                  <td>{item.is_active ? "Yes" : "No"}</td>
                  <td>{item.notes ?? "-"}</td>
                  <td>
                    <button
                      className="secondary-button"
                      onClick={() => {
                        setEditingPackageId(item.id);
                        setPackageForm({
                          package_name: item.package_name,
                          package_code: item.package_code,
                          status: item.status,
                          is_active: item.is_active,
                          notes: item.notes ?? "",
                        });
                      }}
                    >
                      Edit
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
