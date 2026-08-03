import { useEffect, useMemo, useState } from "react";
import { PaginatedTable } from "../components/ui/PaginatedTable";
import { api } from "../lib/api";
import { formatEcpm, formatNumber, formatRevenue } from "../lib/format";
import type { DailyDimensionReportRow, ManagedAccountResource, ManagedSiteResource } from "../types/api";
import "./DimensionReportsPage.css";

type ReportMode = "account" | "site";

function percent(value: string): string {
  return `${(Number(value) * 100).toFixed(2)}%`;
}

export function DimensionReportsPage() {
  const [mode, setMode] = useState<ReportMode>("account");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [accountId, setAccountId] = useState<number | null>(null);
  const [siteId, setSiteId] = useState<number | null>(null);
  const [countryCode, setCountryCode] = useState("");
  const [slotId, setSlotId] = useState("");
  const [accounts, setAccounts] = useState<ManagedAccountResource[]>([]);
  const [sites, setSites] = useState<ManagedSiteResource[]>([]);
  const [items, setItems] = useState<DailyDimensionReportRow[]>([]);
  const [available, setAvailable] = useState(true);
  const [availableFrom, setAvailableFrom] = useState("2026-08-02");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.listResources().then((bundle) => {
      setAccounts(bundle.accounts ?? []);
      setSites(bundle.sites ?? []);
    }).catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load resources"));
  }, []);

  const visibleSites = useMemo(
    () => (accountId ? sites.filter((site) => site.account_id === accountId) : sites),
    [accountId, sites],
  );

  const load = async () => {
    if (!startDate || !endDate) {
      setError("Start and end dates are required.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const result = mode === "account"
        ? await api.listAccountDailyDimensions(startDate, endDate, accountId, countryCode, slotId)
        : await api.listSiteDailyDimensions(startDate, endDate, accountId, siteId, countryCode, slotId);
      setItems(result.items ?? []);
      setAvailable(result.dimension_data_available);
      setAvailableFrom(result.available_from);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load dimension reports");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page-stack">
      <div className="page-header"><h2>Dimension Reports</h2></div>
      <div className="filters-panel report-filters-panel">
        <div className="filters-row">
          <div className="field">
            <label className="field-label">Level</label>
            <div className="segmented-control">
              <button className={mode === "account" ? "active" : ""} onClick={() => setMode("account")}>Account</button>
              <button className={mode === "site" ? "active" : ""} onClick={() => setMode("site")}>Site</button>
            </div>
          </div>
          <div className="field">
            <label className="field-label">Account</label>
            <select className="field-control" value={accountId ?? ""} onChange={(event) => { setAccountId(event.target.value ? Number(event.target.value) : null); setSiteId(null); }}>
              <option value="">All Accounts</option>
              {accounts.map((account) => <option key={account.id} value={account.id}>{account.account_name}</option>)}
            </select>
          </div>
          {mode === "site" && (
            <div className="field">
              <label className="field-label">Site</label>
              <select className="field-control" value={siteId ?? ""} onChange={(event) => setSiteId(event.target.value ? Number(event.target.value) : null)}>
                <option value="">All Sites</option>
                {visibleSites.map((site) => <option key={site.id} value={site.id}>{site.site_name}</option>)}
              </select>
            </div>
          )}
          <div className="field"><label className="field-label">Start Date</label><input className="field-control" type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} /></div>
          <div className="field"><label className="field-label">End Date</label><input className="field-control" type="date" value={endDate} onChange={(event) => setEndDate(event.target.value)} /></div>
          <div className="field"><label className="field-label">Country Code</label><input className="field-control" value={countryCode} onChange={(event) => setCountryCode(event.target.value.toUpperCase())} /></div>
          <div className="field"><label className="field-label">Ad Slot ID</label><input className="field-control" value={slotId} onChange={(event) => setSlotId(event.target.value)} /></div>
          <button className="primary-button" onClick={() => void load()} disabled={loading}>{loading ? "..." : "Query"}</button>
        </div>
      </div>
      {error && <p className="login-error">{error}</p>}
      {!available && <p className="empty-state">Dimension data is available from {availableFrom}.</p>}
      <PaginatedTable
        items={items}
        loading={loading}
        keyExtractor={(row, index) => `${row.account_id}-${row.site_id ?? 0}-${row.report_date}-${row.ad_country_code}-${row.ad_slot_id}-${index}`}
        renderHeader={() => <tr><th>Account</th>{mode === "site" && <th>Site</th>}<th>Date</th><th>Country</th><th>Ad Slot</th><th>Requests</th><th>Responses</th><th>Impressions</th><th>Clicks</th><th>Revenue</th><th>eCPM</th><th>Coverage</th><th>CTR</th><th>Impression Rate</th><th>Hours</th><th>Source</th></tr>}
        renderRow={(row) => <><td>{row.account_name}</td>{mode === "site" && <td>{row.site_name}</td>}<td>{row.report_date}</td><td>{row.ad_country_name || row.ad_country_code}</td><td>{row.ad_slot_name || row.ad_slot_id}</td><td>{formatNumber(row.requests)}</td><td>{formatNumber(row.responses_served)}</td><td>{formatNumber(row.impressions)}</td><td>{formatNumber(row.clicks)}</td><td>{formatRevenue(row.revenue)}</td><td>{formatEcpm(row.ecpm)}</td><td>{percent(row.coverage_rate)}</td><td>{percent(row.click_through_rate)}</td><td>{percent(row.impression_rate)}</td><td>{row.coverage_hours}/{row.expected_hours}</td><td>Authoritative Daily</td></>}
        renderLoading={() => <tr><td colSpan={mode === "site" ? 16 : 15}>Loading...</td></tr>}
        renderEmpty={() => <tr><td colSpan={mode === "site" ? 16 : 15}>No finalized dimension report is available.</td></tr>}
      />
    </div>
  );
}
