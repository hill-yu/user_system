import { useEffect, useMemo, useState } from "react";
import { downloadCsv } from "../lib/csv";
import { api } from "../lib/api";
import { formatEcpm, formatNumber, formatPercent, formatRevenue } from "../lib/format";
import { PaginatedTable } from "../components/ui/PaginatedTable";
import { DateShortcuts } from "../components/ui/DateShortcuts";
import { TimezoneSelector } from "../components/ui/TimezoneSelector";
import type { CurrencyInfo, ManagedAccountResource, ManagedSiteResource, SiteDailyReportRow } from "../types/api";

export function SiteReportsPage() {
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [items, setItems] = useState<SiteDailyReportRow[]>([]);
  const [accounts, setAccounts] = useState<ManagedAccountResource[]>([]);
  const [sites, setSites] = useState<ManagedSiteResource[]>([]);
  const [selectedAccountId, setSelectedAccountId] = useState<number | null>(null);
  const [selectedSiteId, setSelectedSiteId] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [resourceError, setResourceError] = useState("");
  const [currencies, setCurrencies] = useState<CurrencyInfo[]>([]);
  const [displayCurrency, setDisplayCurrency] = useState("USD");
  const [reportTimezone, setReportTimezone] = useState("UTC");
  const [resolvedTimezone, setResolvedTimezone] = useState("UTC");

  useEffect(() => {
    api.listResources()
      .then((res) => {
        setAccounts(res.accounts);
        setSites(res.sites);
      })
      .catch((err: unknown) => {
        setResourceError(err instanceof Error ? err.message : "Failed to load resources");
      });

    api.listCurrencies()
      .then(setCurrencies)
      .catch(() => {
        setCurrencies([
          { code: "USD", name: "US Dollar", symbol: "$" },
          { code: "CNY", name: "Chinese Yuan", symbol: "CNY" },
          { code: "HKD", name: "Hong Kong Dollar", symbol: "HKD" },
          { code: "GBP", name: "British Pound", symbol: "GBP" },
          { code: "EUR", name: "Euro", symbol: "EUR" },
        ]);
      });
  }, []);

  useEffect(() => {
    if (selectedAccountId) {
      const account = accounts.find((item) => item.id === selectedAccountId);
      setDisplayCurrency(account?.display_currency || "USD");
      setReportTimezone(account?.default_display_timezone || "UTC");
      return;
    }
    setDisplayCurrency("USD");
    setReportTimezone("UTC");
  }, [selectedAccountId, accounts]);

  const filteredSites = useMemo(
    () => (selectedAccountId ? sites.filter((site) => site.account_id === selectedAccountId) : sites),
    [selectedAccountId, sites],
  );

  const filteredItems = useMemo(
    () =>
      items.filter((item) => {
        if (selectedAccountId && item.account_id !== selectedAccountId) {
          return false;
        }
        if (selectedSiteId && item.site_id !== selectedSiteId) {
          return false;
        }
        return true;
      }),
    [items, selectedAccountId, selectedSiteId],
  );

  const totals = filteredItems.reduce(
    (acc, row) => ({
      requests: acc.requests + row.requests,
      responses: acc.responses + row.responses_served,
      impressions: acc.impressions + row.impressions,
      clicks: acc.clicks + row.clicks,
      revenue: acc.revenue + Number(row.revenue),
    }),
    { requests: 0, responses: 0, impressions: 0, clicks: 0, revenue: 0 },
  );

  const load = async () => {
    if (!startDate || !endDate) {
      setError("Start and end dates are required.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const data = await api.listSiteDailyReports(
        startDate,
        endDate,
        selectedAccountId,
        selectedSiteId,
        displayCurrency,
        reportTimezone,
      );
      setItems(data.items);
      setResolvedTimezone(data.timezone);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load reports");
    } finally {
      setLoading(false);
    }
  };

  const exportRows = () => {
    if (filteredItems.length === 0) {
      return;
    }

    downloadCsv(
      `site-reports-${startDate}-to-${endDate}.csv`,
      [
        { header: "Account", value: (row: SiteDailyReportRow) => row.external_account_key },
        { header: "Node", value: (row: SiteDailyReportRow) => row.node_account_key },
        { header: "Site", value: (row: SiteDailyReportRow) => row.site_name },
        { header: "Date", value: (row: SiteDailyReportRow) => row.report_date },
        { header: "Requests", value: (row: SiteDailyReportRow) => row.requests },
        { header: "Responses", value: (row: SiteDailyReportRow) => row.responses_served },
        { header: "Match Rate", value: (row: SiteDailyReportRow) => formatPercent(row.match_rate) },
        { header: "Impressions", value: (row: SiteDailyReportRow) => row.impressions },
        { header: "Fill Rate", value: (row: SiteDailyReportRow) => formatPercent(row.fill_rate) },
        { header: "Clicks", value: (row: SiteDailyReportRow) => row.clicks },
        { header: "Revenue", value: (row: SiteDailyReportRow) => row.revenue },
        { header: "eCPM", value: (row: SiteDailyReportRow) => row.ecpm },
        { header: "Currency", value: (row: SiteDailyReportRow) => row.currency },
      ],
      filteredItems,
    );
  };

  return (
    <div className="page-stack">
      <div className="page-header">
        <div>
          <h2>Site Reports</h2>
          <p>Daily site totals for the selected date range.</p>
        </div>
      </div>

      {resourceError && <p className="login-error">{resourceError}</p>}

      <div className="filters-panel report-filters-panel">
        <div className="field">
          <label className="field-label">Account</label>
          <select
            className="field-control"
            value={selectedAccountId ?? ""}
            onChange={(e) => {
              const nextValue = e.target.value ? Number(e.target.value) : null;
              setSelectedAccountId(nextValue);
              setSelectedSiteId(null);
            }}
          >
            <option value="">All Accounts</option>
            {accounts.map((account) => (
              <option key={account.id} value={account.id}>
                {account.account_name} ({account.external_account_key})
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label className="field-label">Site</label>
          <select
            className="field-control"
            value={selectedSiteId ?? ""}
            onChange={(e) => setSelectedSiteId(e.target.value ? Number(e.target.value) : null)}
          >
            <option value="">All Sites</option>
            {filteredSites.map((site) => (
              <option key={site.id} value={site.id}>
                {site.site_name}
              </option>
            ))}
          </select>
        </div>

        <div className="filters-row">
          <TimezoneSelector
            value={reportTimezone}
            defaultTimezone={
              selectedAccountId
                ? (accounts.find((item) => item.id === selectedAccountId)?.default_display_timezone ?? "UTC")
                : "UTC"
            }
            onChange={setReportTimezone}
          />
          <div className="field">
            <label className="field-label">Display Currency</label>
            <select
              className="field-control"
              value={displayCurrency}
              onChange={(e) => setDisplayCurrency(e.target.value)}
            >
              {currencies.map((currency) => (
                <option key={currency.code} value={currency.code}>
                  {currency.code} ({currency.symbol})
                </option>
              ))}
            </select>
          </div>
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
            onSelect={(start, end) => {
              setStartDate(start);
              setEndDate(end);
            }}
          />
          <button className="primary-button" onClick={load} disabled={loading}>
            {loading ? "Loading..." : "Query"}
          </button>
          <button className="secondary-button" onClick={exportRows} disabled={filteredItems.length === 0}>
            Export CSV
          </button>
        </div>
      </div>

      {error && <p className="login-error">{error}</p>}

      <div className="stats-grid">
        <div className="stat-card">
          <span className="stat-label">Rows</span>
          <strong className="stat-value">{formatNumber(filteredItems.length)}</strong>
        </div>
        <div className="stat-card">
          <span className="stat-label">Timezone</span>
          <strong className="stat-value" style={{ fontSize: "16px" }}>{resolvedTimezone}</strong>
        </div>
        <div className="stat-card">
          <span className="stat-label">Requests</span>
          <strong className="stat-value">{formatNumber(totals.requests)}</strong>
        </div>
        <div className="stat-card">
          <span className="stat-label">Responses</span>
          <strong className="stat-value">{formatNumber(totals.responses)}</strong>
        </div>
        <div className="stat-card">
          <span className="stat-label">Impressions</span>
          <strong className="stat-value">{formatNumber(totals.impressions)}</strong>
        </div>
        <div className="stat-card">
          <span className="stat-label">Revenue</span>
          <strong className="stat-value">{formatRevenue(totals.revenue.toFixed(6))}</strong>
        </div>
      </div>

      <div className="table-card">
        <PaginatedTable
          items={filteredItems}
          loading={loading}
          pageSizeOptions={[10, 20, 50]}
          defaultPageSize={10}
          keyExtractor={(row, index) => `${row.site_id}-${row.report_date}-${index}`}
          renderHeader={() => (
            <tr>
              <th>Account</th>
              <th>Node</th>
              <th>Site</th>
              <th>Date</th>
              <th>Requests</th>
              <th>Responses</th>
              <th>Match Rate</th>
              <th>Impressions</th>
              <th>Fill Rate</th>
              <th>Clicks</th>
              <th>Revenue</th>
              <th>eCPM</th>
              <th>Currency</th>
            </tr>
          )}
          renderRow={(row) => (
            <>
              <td>{row.external_account_key}</td>
              <td>{row.node_account_key}</td>
              <td>{row.site_name}</td>
              <td>{row.report_date}</td>
              <td>{formatNumber(row.requests)}</td>
              <td>{formatNumber(row.responses_served)}</td>
              <td>{formatPercent(row.match_rate)}</td>
              <td>{formatNumber(row.impressions)}</td>
              <td>{formatPercent(row.fill_rate)}</td>
              <td>{formatNumber(row.clicks)}</td>
              <td>{formatRevenue(row.revenue)}</td>
              <td>{formatEcpm(row.ecpm)}</td>
              <td>{row.currency}</td>
            </>
          )}
          renderLoading={() => (
            <tr>
              <td colSpan={13} className="empty-cell">
                Loading...
              </td>
            </tr>
          )}
          renderEmpty={() => (
            <tr>
              <td colSpan={13} className="empty-cell">
                No data. Set dates and click Query.
              </td>
            </tr>
          )}
        />
      </div>
    </div>
  );
}
