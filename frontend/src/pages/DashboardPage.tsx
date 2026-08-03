import { useEffect, useState } from "react";
import { useAuth } from "../contexts/AuthContext";
import { api } from "../lib/api";
import { downloadCsv } from "../lib/csv";
import { formatEcpm, formatNumber, formatRevenue } from "../lib/format";
import { DateShortcuts } from "../components/ui/DateShortcuts";
import type { OverviewReportResponse } from "../types/api";

function getDefaultDateRange(): { startDate: string; endDate: string } {
  return {
    startDate: "2026-04-01",
    endDate: "2026-04-30",
  };
}

export function DashboardPage() {
  const defaults = getDefaultDateRange();
  const [startDate, setStartDate] = useState(defaults.startDate);
  const [endDate, setEndDate] = useState(defaults.endDate);
  const [overview, setOverview] = useState<OverviewReportResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [lastSyncTime, setLastSyncTime] = useState<string | null>(null);
  const { user } = useAuth();

  const loadOverview = async (nextStartDate = startDate, nextEndDate = endDate) => {
    if (!nextStartDate || !nextEndDate) {
      setError("Start and end dates are required.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const data = await api.getOverviewReport(nextStartDate, nextEndDate);
      setOverview(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load overview");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setOverview(null);
    setError("");
    setLastSyncTime(null);
    api.listSyncJobs().then((jobs) => {
      const successJobs = jobs.items.filter((j) => j.status === "success");
      if (successJobs.length > 0) {
        const latest = successJobs[0];
        setStartDate(latest.start_date ?? defaults.startDate);
        setEndDate(latest.end_date ?? defaults.endDate);
        setLastSyncTime(latest.finished_at || latest.created_at);
        void loadOverview(latest.start_date ?? defaults.startDate, latest.end_date ?? defaults.endDate);
      } else {
        void loadOverview(defaults.startDate, defaults.endDate);
      }
    }).catch(() => void loadOverview(defaults.startDate, defaults.endDate));
  }, [user?.id]);

  useEffect(() => {
    api.listSyncJobs().then((jobs) => {
      const ok = jobs.items.filter((j) => j.status === "success");
      if (ok.length > 0) {
        setLastSyncTime(ok[0].finished_at || ok[0].created_at);
      }
    }).catch(() => {});
  }, [user?.id]);

  const exportOverview = () => {
    if (!overview) {
      return;
    }

    downloadCsv(
      `dashboard-overview-${startDate}-to-${endDate}.csv`,
      [
        { header: "Start Date", value: () => startDate },
        { header: "End Date", value: () => endDate },
        { header: "Accounts", value: (row) => row.account_count },
        { header: "Sites", value: (row) => row.site_count },
        { header: "Links", value: (row) => row.link_count },
        { header: "Requests", value: (row) => row.requests },
        { header: "Responses", value: (row) => row.responses_served },
        { header: "Impressions", value: (row) => row.impressions },
        { header: "Clicks", value: (row) => row.clicks },
        { header: "Revenue", value: (row) => row.revenue },
        { header: "eCPM", value: (row) => row.ecpm },
      ],
      [overview],
    );
  };

  return (
    <div className="page-stack">
      <div className="page-header">
        <div>
          <h2>Dashboard</h2>
          <p>Overview of synced resources and report totals for the selected date range.</p>
          <p className="empty-note" style={{ marginTop: "6px" }}>
            Last synced: {lastSyncTime ?? "No successful sync yet"}
          </p>
        </div>
      </div>

      <div className="filters-panel">
        <div className="filters-row">
          <div className="field">
            <label className="field-label">Start Date</label>
            <input className="field-control" type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
          </div>
          <div className="field">
            <label className="field-label">End Date</label>
            <input className="field-control" type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
          </div>
          <DateShortcuts
            activeStart={startDate}
            activeEnd={endDate}
            onSelect={(s, e) => { setStartDate(s); setEndDate(e); void loadOverview(s, e); }}
          />
          <button className="primary-button" onClick={() => void loadOverview()} disabled={loading}>
            {loading ? "Loading..." : "Refresh"}
          </button>
          <button className="secondary-button" onClick={exportOverview} disabled={!overview}>
            Export CSV
          </button>
        </div>
      </div>
{error && <p className="login-error">{error}</p>}

      <div className="stats-grid">
        <div className="stat-card">
          <span className="stat-label">Accounts</span>
          <strong className="stat-value">
            {loading ? <span className="skeleton skeleton-value" style={{display:"inline-block"}} /> : overview ? formatNumber(overview.account_count) : "--"}
          </strong>
        </div>
        <div className="stat-card">
          <span className="stat-label">Sites</span>
          <strong className="stat-value">
            {loading ? <span className="skeleton skeleton-value" style={{display:"inline-block"}} /> : overview ? formatNumber(overview.site_count) : "--"}
          </strong>
        </div>
        <div className="stat-card">
          <span className="stat-label">Links</span>
          <strong className="stat-value">
            {loading ? <span className="skeleton skeleton-value" style={{display:"inline-block"}} /> : user?.role !== "viewer" && overview ? formatNumber(overview.link_count) : "--"}
          </strong>
        </div>
        <div className="stat-card">
          <span className="stat-label">Revenue</span>
          <strong className="stat-value">
            {loading ? <span className="skeleton skeleton-value" style={{display:"inline-block"}} /> : overview ? formatRevenue(overview.revenue) : "--"}
          </strong>
        </div>
      </div>

      <div className="section-card">
        <div className="section-card-header">
          <h2>Report Summary</h2>
          <p>Traffic and revenue totals for the currently selected range.</p>
        </div>
        <div className="section-card-body">
          <dl className="meta-list">
            <div>
              <dt>Requests</dt>
              <dd>{overview ? formatNumber(overview.requests) : "--"}</dd>
            </div>
            <div>
              <dt>Responses</dt>
              <dd>{overview ? formatNumber(overview.responses_served) : "--"}</dd>
            </div>
            <div>
              <dt>Impressions</dt>
              <dd>{overview ? formatNumber(overview.impressions) : "--"}</dd>
            </div>
            <div>
              <dt>Clicks</dt>
              <dd>{overview ? formatNumber(overview.clicks) : "--"}</dd>
            </div>
            <div>
              <dt>Revenue</dt>
              <dd>{overview ? formatRevenue(overview.revenue) : "--"}</dd>
            </div>
            <div>
              <dt>eCPM</dt>
              <dd>{overview ? formatEcpm(overview.ecpm) : "--"}</dd>
            </div>
          </dl>
        </div>
      </div>
    </div>
  );
}
