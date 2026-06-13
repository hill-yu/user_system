import { useEffect, useMemo, useState } from "react";
import { controlPlaneApi } from "../lib/controlPlaneApi";
import type {
  ControlPlaneOAuthApp,
  ControlPlaneOAuthCallbackImportRequest,
} from "../types/api";

function parseCallbackFile(text: string): ControlPlaneOAuthCallbackImportRequest {
  const payload = JSON.parse(text) as Record<string, unknown>;
  if (typeof payload.state !== "string" || typeof payload.code !== "string") {
    throw new Error("The callback JSON must include state and code.");
  }
  return {
    state: payload.state,
    code: payload.code,
    redirect_uri: typeof payload.redirect_uri === "string" ? payload.redirect_uri : null,
    callback_url: typeof payload.callback_url === "string" ? payload.callback_url : null,
    scope: typeof payload.scope === "string" ? payload.scope : null,
    iss: typeof payload.iss === "string" ? payload.iss : null,
    downloaded_at: typeof payload.downloaded_at === "string" ? payload.downloaded_at : null,
  };
}

export function OAuthAppsPage() {
  const [apps, setApps] = useState<ControlPlaneOAuthApp[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busyAppId, setBusyAppId] = useState<number | null>(null);
  const [selectedAppId, setSelectedAppId] = useState<number | null>(null);
  const [importing, setImporting] = useState(false);

  const selectedApp = useMemo(
    () => apps.find((item) => item.id === selectedAppId) ?? null,
    [apps, selectedAppId],
  );

  const loadApps = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await controlPlaneApi.listOAuthApps();
      setApps(data.items);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load OAuth apps");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadApps();
  }, []);

  const handleGenerateUrl = async (oauthAppId: number) => {
    setBusyAppId(oauthAppId);
    setError("");
    setMessage("");
    try {
      const result = await controlPlaneApi.generateAuthorizationUrl(oauthAppId);
      window.open(result.authorization_url, "_blank", "noopener,noreferrer");
      setMessage(`Authorization window opened for OAuth app #${oauthAppId}.`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to create authorization URL");
    } finally {
      setBusyAppId(null);
    }
  };

  const handleImportFile = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) {
      return;
    }
    setImporting(true);
    setError("");
    setMessage("");
    try {
      const payload = parseCallbackFile(await file.text());
      const result = await controlPlaneApi.importCallbackJson(payload);
      setSelectedAppId(result.oauth_app_id);
      setMessage(
        `Imported callback JSON for OAuth app #${result.oauth_app_id}. Authorization status: ${result.authorization_status}.`,
      );
      await loadApps();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to import callback JSON");
    } finally {
      setImporting(false);
    }
  };

  return (
    <div className="page-stack">
      <div className="page-header">
        <div>
          <h2>OAuth Setup</h2>
          <p>Generate Google authorization links, then import the callback JSON downloaded from the node site.</p>
        </div>
      </div>

      <div className="section-card">
        <div className="section-card-header">
          <h2>Callback Workflow</h2>
          <p>
            Use each node domain as the Google redirect URI. After Google returns to the node callback page, let that
            page download the callback JSON, then upload the JSON here.
          </p>
        </div>
        <div className="section-card-body">
          <div className="form-grid">
            <div className="field">
              <label className="field-label">Selected OAuth App</label>
              <select
                className="field-control"
                value={selectedAppId ?? ""}
                onChange={(e) => setSelectedAppId(e.target.value ? Number(e.target.value) : null)}
              >
                <option value="">Choose an OAuth app</option>
                {apps.map((app) => (
                  <option key={app.id} value={app.id}>
                    #{app.id} account {app.account_id} - {app.redirect_uri}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label className="field-label">Import Callback JSON</label>
              <input className="field-control" type="file" accept="application/json" onChange={(e) => void handleImportFile(e)} />
            </div>
          </div>
          {selectedApp && (
            <div className="token-panel" style={{ marginTop: 16 }}>
              <div className="meta-list">
                <div>
                  <dt>Redirect URI</dt>
                  <dd>{selectedApp.redirect_uri}</dd>
                </div>
                <div>
                  <dt>Scopes</dt>
                  <dd>{selectedApp.scopes}</dd>
                </div>
                <div>
                  <dt>Status</dt>
                  <dd>{selectedApp.authorization_status}</dd>
                </div>
                <div>
                  <dt>Refresh Token</dt>
                  <dd>{selectedApp.refresh_token_present ? "Present" : "Missing"}</dd>
                </div>
              </div>
              <div style={{ marginTop: 16 }}>
                <button
                  className="primary-button"
                  onClick={() => void handleGenerateUrl(selectedApp.id)}
                  disabled={busyAppId === selectedApp.id}
                >
                  {busyAppId === selectedApp.id ? "Opening..." : "Open Google Authorization"}
                </button>
              </div>
            </div>
          )}
          {error && <p className="login-error" style={{ marginTop: 12 }}>{error}</p>}
          {message && <p className="success-note" style={{ marginTop: 12 }}>{message}</p>}
          {importing && <p className="empty-note">Importing callback JSON...</p>}
        </div>
      </div>

      <div className="table-card">
        <table className="data-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Account</th>
              <th>Redirect URI</th>
              <th>Auth Status</th>
              <th>Refresh Token</th>
              <th>Updated</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={6} className="empty-cell">Loading...</td></tr>
            ) : apps.length === 0 ? (
              <tr><td colSpan={6} className="empty-cell">No OAuth apps found.</td></tr>
            ) : (
              apps.map((app) => (
                <tr key={app.id}>
                  <td>{app.id}</td>
                  <td>{app.account_id}</td>
                  <td>{app.redirect_uri}</td>
                  <td>{app.authorization_status}</td>
                  <td>{app.refresh_token_present ? "Present" : "Missing"}</td>
                  <td>{app.refresh_token_updated_at ?? "--"}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
