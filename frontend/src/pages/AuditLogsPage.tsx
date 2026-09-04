import { useEffect, useState } from "react";
import { api } from "../lib/api";
import type { AuditLogRead } from "../types/api";
import { formatDatetime } from "../lib/format";

export function AuditLogsPage() {
  const [logs, setLogs] = useState<AuditLogRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    setLoading(true);
    setError("");
    api
      .listAuditLogs()
      .then((data) => setLogs(data.items))
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load audit logs"))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="page-stack">
      <div className="page-header">
        <div>
          <h2>Audit Logs</h2>
          <p>Recorded actions including user management, permission changes, and sync triggers.</p>
        </div>
      </div>

      {error && <p className="login-error">{error}</p>}

      <div className="table-card">
        <table className="data-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Actor</th>
              <th>Action</th>
              <th>Target Type</th>
              <th>Target ID</th>
              <th>Time</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={6} className="empty-cell">Loading...</td></tr>
            ) : logs.length === 0 ? (
              <tr><td colSpan={6} className="empty-cell">No audit logs found.</td></tr>
            ) : (
              logs.map((log) => (
                <tr key={log.id}>
                  <td>{log.id}</td>
                  <td>{log.actor_user_id ?? "--"}</td>
                  <td>{log.action_type}</td>
                  <td>{log.target_type}</td>
                  <td>{log.target_id}</td>
                  <td>{formatDatetime(log.created_at)}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
