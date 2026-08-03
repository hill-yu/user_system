import { useEffect, useMemo, useState } from "react";
import { useAuth } from "../contexts/AuthContext";
import { downloadCsv } from "../lib/csv";
import { api } from "../lib/api";
import { formatEcpm, formatNumber, formatRevenue } from "../lib/format";
import { PaginatedTable } from "../components/ui/PaginatedTable";
import { DateShortcuts } from "../components/ui/DateShortcuts";
import { TimezoneSelector } from "../components/ui/TimezoneSelector";
import type { AppPackageDailyReportRow, AppPackageResource, CurrencyInfo } from "../types/api";

export function AppPackageReportsPage() {
  const { user } = useAuth();
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [items, setItems] = useState<AppPackageDailyReportRow[]>([]);
  const [appPackages, setAppPackages] = useState<AppPackageResource[]>([]);
  const [selectedAppPackageId, setSelectedAppPackageId] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [resourceError, setResourceError] = useState("");
  const [currencies, setCurrencies] = useState<CurrencyInfo[]>([]);
  const [displayCurrency, setDisplayCurrency] = useState("USD");
  const [reportTimezone, setReportTimezone] = useState("UTC");
  const [resolvedTimezone, setResolvedTimezone] = useState("UTC");

  useEffect(() => {
    setItems([]);
    setAppPackages([]);
    setSelectedAppPackageId(null);
    setError("");
    setResourceError("");
    setResolvedTimezone("UTC");

    api.listResources()
      .then((res) => {
        setAppPackages(res.app_packages ?? []);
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
  }, [user?.id]);

  const filteredItems = useMemo(
    () =>
      items.filter((item) => {
        if (selectedAppPackageId && item.app_package_id !== selectedAppPackageId) {
          return false;
        }
        return true;
      }),
    [items, selectedAppPackageId],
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
      const data = await api.listAppPackageDailyReports(
        startDate,
        endDate,
        selectedAppPackageId,
        displayCurrency,
        reportTimezone,
      );
      setItems(data.items ?? []);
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
      `app-package-reports-${startDate}-to-${endDate}.csv`,
      [
        { header: "App Package", value: (row: AppPackageDailyReportRow) => row.app_package_name },
        { header: "Package Code", value: (row: AppPackageDailyReportRow) => row.app_package_code },
        { header: "Date", value: (row: AppPackageDailyReportRow) => row.report_date },
        { header: "Sites", value: (row: AppPackageDailyReportRow) => row.site_count },
        { header: "Requests", value: (row: AppPackageDailyReportRow) => row.requests },
        { header: "Responses", value: (row: AppPackageDailyReportRow) => row.responses_served },
        { header: "Impressions", value: (row: AppPackageDailyReportRow) => row.impressions },
        { header: "Clicks", value: (row: AppPackageDailyReportRow) => row.clicks },
        { header: "Revenue", value: (row: AppPackageDailyReportRow) => row.revenue },
        { header: "eCPM", value: (row: AppPackageDailyReportRow) => row.ecpm },
        { header: "Currency", value: (row: AppPackageDailyReportRow) => row.currency },
      ],
      filteredItems,
    );
  };

  return (
    <div className="page-stack">
      <div className="page-header">
        <div>
          <h2>App Package Reports</h2>
          <p>Daily revenue totals grouped by app package ownership.</p>
        </div>
      </div>

      {resourceError && <p className="login-error">{resourceError}</p>}

      <div className="filters-panel report-filters-panel">
        <div className="field">
          <label className="field-label">App Package</label>
          <select
            className="field-control"
            value={selectedAppPackageId ?? ""}
            onChange={(e) => setSelectedAppPackageId(e.target.value ? Number(e.target.value) : null)}
          >
            <option value="">All App Packages</option>
            {appPackages.map((appPackage) => (
              <option key={appPackage.id} value={appPackage.id}>
                {appPackage.package_name} ({appPackage.package_code})
              </option>
            ))}
          </select>
        </div>

        <div className="filters-row">
          <TimezoneSelector value={reportTimezone} defaultTimezone="UTC" onChange={setReportTimezone} />
          <div className="field">
            <label className="field-label">Display Currency</label>
            <select className="field-control" value={displayCurrency} onChange={(e) => setDisplayCurrency(e.target.value)}>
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
          keyExtractor={(row, index) => `${row.app_package_id}-${row.report_date}-${index}`}
          renderHeader={() => (
            <tr>
              <th>App Package</th>
              <th>Code</th>
              <th>Date</th>
              <th>Sites</th>
              <th>Requests</th>
              <th>Responses</th>
              <th>Impressions</th>
              <th>Clicks</th>
              <th>Revenue</th>
              <th>eCPM</th>
              <th>Currency</th>
            </tr>
          )}
          renderRow={(row) => (
            <>
              <td>{row.app_package_name}</td>
              <td>{row.app_package_code}</td>
              <td>{row.report_date}</td>
              <td>{formatNumber(row.site_count)}</td>
              <td>{formatNumber(row.requests)}</td>
              <td>{formatNumber(row.responses_served)}</td>
              <td>{formatNumber(row.impressions)}</td>
              <td>{formatNumber(row.clicks)}</td>
              <td>{formatRevenue(row.revenue)}</td>
              <td>{formatEcpm(row.ecpm)}</td>
              <td>{row.currency}</td>
            </>
          )}
          renderLoading={() => (
            <tr>
              <td colSpan={11} className="empty-cell">
                Loading...
              </td>
            </tr>
          )}
          renderEmpty={() => (
            <tr>
              <td colSpan={11} className="empty-cell">
                No data. Set dates and click Query.
              </td>
            </tr>
          )}
        />
      </div>
    </div>
  );
}
