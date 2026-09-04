import { useEffect, useMemo, useState } from "react";
import { api } from "../lib/api";
import { StatusBadge } from "../components/ui/StatusBadge";
import type { ManagedNodeResource, SyncJobDetailResponse, SyncJobResponse } from "../types/api";
import { formatDate, formatDatetime } from "../lib/format";
import { DateShortcuts } from "../components/ui/DateShortcuts";

const TERMINAL_STATUSES = new Set(["success", "failed", "cancelled"]);

export function SyncJobsPage() {
  const [jobs, setJobs] = useState<SyncJobResponse[]>([]);
  const [selectedJob, setSelectedJob] = useState<SyncJobDetailResponse | null>(null);
  const [selectedJobId, setSelectedJobId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState("");

  const [syncMode, setSyncMode] = useState<"single_day" | "date_range" | "full">("single_day");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [syncResources, setSyncResources] = useState(true);
  const [syncReports, setSyncReports] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [syncError, setSyncError] = useState("");
  const [syncResult, setSyncResult] = useState<string | null>(null);
  const [nodes, setNodes] = useState<ManagedNodeResource[]>([]);
  const [selectedNodeIds, setSelectedNodeIds] = useState<number[]>([]);

  const loadJobs = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api.listSyncJobs();
      setJobs(data.items);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load sync jobs");
    } finally {
      setLoading(false);
    }
  };

  const loadJobDetail = async (jobId: number) => {
    setDetailLoading(true);
    setSelectedJobId(jobId);
    setError("");
    try {
      const data = await api.getSyncJob(jobId);
      setSelectedJob(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load sync job details");
    } finally {
      setDetailLoading(false);
    }
  };

  useEffect(() => {
    void loadJobs();
  }, []);

  useEffect(() => {
    const loadResources = async () => {
      try {
        const data = await api.listResources();
        setNodes(data.nodes);
      } catch {
        setNodes([]);
      }
    };
    void loadResources();
  }, []);

  const activeJob = useMemo(
    () => jobs.find((job) => !TERMINAL_STATUSES.has(job.status)),
    [jobs],
  );

  useEffect(() => {
    if (!syncing && !activeJob && !(selectedJob && !TERMINAL_STATUSES.has(selectedJob.status))) {
      return;
    }

    const intervalId = window.setInterval(() => {
      void loadJobs();
      if (selectedJobId) {
        void loadJobDetail(selectedJobId);
      }
    }, 4000);

    return () => window.clearInterval(intervalId);
  }, [activeJob, selectedJob, selectedJobId, syncing]);

  const handleSync = async () => {
    if (syncMode !== "full" && !startDate) {
      setSyncError("Start date is required");
      return;
    }
    if (syncMode === "date_range" && !endDate) {
      setSyncError("End date is required for a date range sync");
      return;
    }

    const effectiveStartDate = startDate || new Date().toISOString().slice(0, 10);
    const effectiveEndDate = syncMode === "date_range" ? endDate : (endDate || effectiveStartDate);

    setSyncing(true);
    setSyncError("");
    setSyncResult(null);
    try {
      const result = await api.runSync({
        sync_mode: syncMode,
        start_date: effectiveStartDate,
        end_date: effectiveEndDate,
        sync_resources: syncResources,
        sync_reports: syncReports,
        node_ids: selectedNodeIds.length > 0 ? selectedNodeIds : undefined,
      });
      setSyncResult(`Sync job #${result.id} triggered with status "${result.status}".`);
      await loadJobs();
      await loadJobDetail(result.id);
    } catch (err: unknown) {
      setSyncError(err instanceof Error ? err.message : "Failed to trigger sync");
    } finally {
      setSyncing(false);
    }
  };

  return (
    <div className="page-stack">
      <div className="page-header">
        <div>
          <h2>Sync Jobs</h2>
          <p>Pull resources and reports from the mid-platform, then inspect per-resource and per-day job details.</p>
        </div>
      </div>

      <div className="section-card">
        <div className="section-card-header">
          <h2>Trigger Sync</h2>
        </div>
        <div className="section-card-body">
          <div className="form-grid">
            <div className="inline-fields">
              <div className="field">
                <label className="field-label">Sync Mode</label>
                <select className="field-control" value={syncMode} onChange={(e) => setSyncMode(e.target.value as typeof syncMode)}>
                  <option value="single_day">Single Day</option>
                  <option value="date_range">Date Range</option>
                  <option value="full">Full Sync</option>
                </select>
              </div>
              <div className="field">
                <label className="field-label">Start Date</label>
                <input className="field-control" type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} required />
              </div>
              {syncMode === "date_range" && (
                <div className="field">
                  <label className="field-label">End Date</label>
                  <input className="field-control" type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
                </div>
              )}
            </div>

            <DateShortcuts
              activeStart={startDate}
              activeEnd={endDate || startDate}
              onSelect={(start, end) => {
                setStartDate(start);
                setEndDate(end);
              }}
            />

            <div className="toggle-row">
              <label>
                <input type="checkbox" checked={syncResources} onChange={(e) => setSyncResources(e.target.checked)} /> Sync Resources
              </label>
              <label>
                <input type="checkbox" checked={syncReports} onChange={(e) => setSyncReports(e.target.checked)} /> Sync Reports
              </label>
            </div>

            <div className="field">
              <label className="field-label">Nodes</label>
              <select
                className="field-control"
                multiple
                value={selectedNodeIds.map(String)}
                onChange={(e) => {
                  const values = Array.from(e.target.selectedOptions, (option) => Number(option.value));
                  setSelectedNodeIds(values);
                }}
                style={{ minHeight: 140 }}
              >
                {nodes.map((node) => (
                  <option key={node.id} value={node.id}>
                    {node.node_account_key} / {node.node_name}
                  </option>
                ))}
              </select>
            </div>

            {syncError && <p className="login-error">{syncError}</p>}
            {syncResult && <p className="success-note">{syncResult}</p>}

            <div>
              <button className="primary-button" onClick={() => void handleSync()} disabled={syncing}>
                {syncing ? "Syncing..." : "Run Sync"}
              </button>
            </div>

            {activeJob && (
              <p className="empty-note">
                Active job #{activeJob.id} is still running. The list refreshes automatically.
              </p>
            )}
          </div>
        </div>
      </div>

      {error && <p className="login-error">{error}</p>}

      <div className="table-card">
        <table className="data-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Type</th>
              <th>Start</th>
              <th>End</th>
              <th>Status</th>
              <th>Started</th>
              <th>Finished</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={8} className="empty-cell">Loading...</td></tr>
            ) : jobs.length === 0 ? (
              <tr><td colSpan={8} className="empty-cell">No sync jobs found.</td></tr>
            ) : (
              jobs.map((job) => (
                <tr key={job.id}>
                  <td>{job.id}</td>
                  <td>{job.sync_type}</td>
                  <td>{formatDate(job.start_date ?? "")}</td>
                  <td>{formatDate(job.end_date ?? "")}</td>
                  <td><StatusBadge status={job.status} /></td>
                  <td>{formatDatetime(job.started_at ?? "")}</td>
                  <td>{formatDatetime(job.finished_at ?? "")}</td>
                  <td>
                    <button
                      className="secondary-button"
                      onClick={() => void loadJobDetail(job.id)}
                      disabled={detailLoading && selectedJobId === job.id}
                    >
                      {detailLoading && selectedJobId === job.id ? "Loading..." : "Details"}
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {selectedJob && (
        <div className="section-card">
          <div className="section-card-header">
            <h2>Job #{selectedJob.id} Details</h2>
            <p>Sub-results captured for this sync job.</p>
          </div>
          <div className="section-card-body">
            <dl className="meta-list">
              <div>
                <dt>Status</dt>
                <dd><StatusBadge status={selectedJob.status} /></dd>
              </div>
              <div>
                <dt>Error</dt>
                <dd>{selectedJob.error_message ?? "--"}</dd>
              </div>
            </dl>
            <div className="table-card" style={{ marginTop: 16 }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Item ID</th>
                    <th>Resource</th>
                    <th>Date</th>
                    <th>Status</th>
                    <th>Error</th>
                    <th>Created</th>
                  </tr>
                </thead>
                <tbody>
                  {selectedJob.items.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="empty-cell">No sync job items recorded.</td>
                    </tr>
                  ) : (
                    selectedJob.items.map((item) => (
                      <tr key={item.id}>
                        <td>{item.id}</td>
                        <td>{item.resource_type}</td>
                        <td>{formatDate(item.resource_date ?? "")}</td>
                        <td><StatusBadge status={item.status} /></td>
                        <td>{item.error_message ?? "--"}</td>
                        <td>{formatDatetime(item.created_at)}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
