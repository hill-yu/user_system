import { useEffect, useState } from "react";
import { useAuth } from "../contexts/AuthContext";
import { downloadCsv } from "../lib/csv";
import { api } from "../lib/api";
import { formatEcpm, formatNumber, formatPercent, formatRevenue } from "../lib/format";
import { PaginatedTable } from "../components/ui/PaginatedTable";
import { DateShortcuts } from "../components/ui/DateShortcuts";
import { TimezoneSelector } from "../components/ui/TimezoneSelector";
import type { AccountDailyReportRow, CurrencyInfo, ManagedAccountResource } from "../types/api";

export function AccountReportsPage() {
  const { user } = useAuth();
  const isSuperUser = user?.role === "super_user";

  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [items, setItems] = useState<AccountDailyReportRow[]>([]);
  const [accounts, setAccounts] = useState<ManagedAccountResource[]>([]);
  const [selectedAccountId, setSelectedAccountId] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [resourceError, setResourceError] = useState("");

  const [sourceCurrencyInput, setSourceCurrencyInput] = useState("");
  const [displayCurrency, setDisplayCurrency] = useState("USD");
  const [savingCurrencySettings, setSavingCurrencySettings] = useState(false);
  const [currencyMsg, setCurrencyMsg] = useState("");
  const [currencies, setCurrencies] = useState<CurrencyInfo[]>([]);
  const [reportTimezone, setReportTimezone] = useState("UTC");
  const [resolvedTimezone, setResolvedTimezone] = useState("UTC");

  useEffect(() => {
    api.listResources()
      .then((res) => setAccounts(res.accounts))
      .catch((err: unknown) => {
        setResourceError(err instanceof Error ? err.message : "Failed to load accounts");
      });

    api.listCurrencies()
      .then(setCurrencies)
      .catch(() => {
        setResourceError("Currency list API unavailable. Using fallback currency list.");
        setCurrencies([
          { code: "USD", name: "US Dollar", symbol: "$" },
          { code: "CNY", name: "Chinese Yuan", symbol: "CNY" },
          { code: "HKD", name: "Hong Kong Dollar", symbol: "HKD" },
          { code: "GBP", name: "British Pound", symbol: "GBP" },
          { code: "IDR", name: "Indonesian Rupiah", symbol: "IDR" },
          { code: "EUR", name: "Euro", symbol: "EUR" },
          { code: "DEM", name: "German Mark", symbol: "DEM" },
        ]);
      });
  }, []);

  useEffect(() => {
    if (selectedAccountId) {
      const account = accounts.find((item) => item.id === selectedAccountId);
      setSourceCurrencyInput(account?.currency || "USD");
      setDisplayCurrency(account?.display_currency || "USD");
      setReportTimezone(account?.default_display_timezone || "UTC");
      setCurrencyMsg("");
      return;
    }
    setSourceCurrencyInput("");
    setDisplayCurrency("USD");
    setReportTimezone("UTC");
  }, [selectedAccountId, accounts]);

  const handleSetSourceCurrency = async () => {
    if (!selectedAccountId || !sourceCurrencyInput.trim() || !displayCurrency.trim()) return;
    setSavingCurrencySettings(true);
    setCurrencyMsg("");
    try {
      const updated = await api.updateAccountCurrency(selectedAccountId, {
        currency: sourceCurrencyInput.trim().toUpperCase(),
        display_currency: displayCurrency.trim().toUpperCase(),
      });
      setAccounts((prev) => prev.map((item) => (item.id === selectedAccountId ? updated : item)));
      setDisplayCurrency(updated.display_currency);
      setCurrencyMsg(`Currency settings saved. Source ${updated.currency}, display ${updated.display_currency}.`);
    } catch (err: unknown) {
      setCurrencyMsg(err instanceof Error ? err.message : "Failed to save currency settings");
    } finally {
      setSavingCurrencySettings(false);
    }
  };

  const load = async () => {
    if (!startDate || !endDate) {
      setError("Start and end dates are required.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const data = await api.listAccountDailyReports(
        startDate,
        endDate,
        selectedAccountId,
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

  const filteredItems = selectedAccountId
    ? items.filter((item) => item.account_id === selectedAccountId)
    : items;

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

  const exportRows = () => {
    if (filteredItems.length === 0) return;
    downloadCsv(
      `account-reports-${startDate}-to-${endDate}.csv`,
      [
        { header: "Account", value: (row: AccountDailyReportRow) => row.account_name || row.external_account_key },
        { header: "External Key", value: (row: AccountDailyReportRow) => row.external_account_key },
        { header: "Date", value: (row: AccountDailyReportRow) => row.report_date },
        { header: "Requests", value: (row: AccountDailyReportRow) => row.requests },
        { header: "Responses", value: (row: AccountDailyReportRow) => row.responses_served },
        { header: "Match Rate", value: (row: AccountDailyReportRow) => formatPercent(row.match_rate) },
        { header: "Impressions", value: (row: AccountDailyReportRow) => row.impressions },
        { header: "Fill Rate", value: (row: AccountDailyReportRow) => formatPercent(row.fill_rate) },
        { header: "Clicks", value: (row: AccountDailyReportRow) => row.clicks },
        { header: "Revenue", value: (row: AccountDailyReportRow) => row.revenue },
        { header: "eCPM", value: (row: AccountDailyReportRow) => row.ecpm },
        { header: "Currency", value: (row: AccountDailyReportRow) => row.currency },
      ],
      filteredItems,
    );
  };

  return (
    <div className="page-stack">
      <div className="page-header">
        <div>
          <h2>Account Reports</h2>
          <p>Daily account totals for the selected date range.</p>
        </div>
      </div>

      {resourceError && <p className="login-error">{resourceError}</p>}

      <div className="filters-panel report-filters-panel">
        <div style={{ display: "flex", gap: "12px", alignItems: "flex-end", flexWrap: "wrap" }}>
          <div className="field" style={{ flex: "1", minWidth: "200px" }}>
            <label className="field-label">Account</label>
            <select
              className="field-control"
              value={selectedAccountId ?? ""}
              onChange={(e) => setSelectedAccountId(e.target.value ? Number(e.target.value) : null)}
            >
              <option value="">All Accounts</option>
              {accounts.map((account) => (
                <option key={account.id} value={account.id}>
                  {account.account_name} ({account.external_account_key})
                </option>
              ))}
            </select>
          </div>

          {isSuperUser && currencies.length > 0 && selectedAccountId && (
            <div style={{ display: "flex", gap: "12px", alignItems: "flex-end", flexWrap: "wrap" }}>
              <div className="field" style={{ minWidth: "160px" }}>
                <label className="field-label">Account Source Currency</label>
                <select
                  className="field-control"
                  value={sourceCurrencyInput}
                  onChange={(e) => setSourceCurrencyInput(e.target.value)}
                >
                  {currencies.map((currency) => (
                    <option key={currency.code} value={currency.code}>
                      {currency.code} ({currency.symbol})
                    </option>
                  ))}
                </select>
              </div>
              <div className="field" style={{ minWidth: "160px" }}>
                <label className="field-label">Default Display Currency</label>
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
              <button
                className="primary-button"
                onClick={handleSetSourceCurrency}
                disabled={savingCurrencySettings || !sourceCurrencyInput.trim() || !displayCurrency.trim()}
              >
                {savingCurrencySettings ? "..." : "Save Currency Settings"}
              </button>
            </div>
          )}
        </div>

        {currencyMsg && (
          <p
            style={{
              fontSize: "12px",
              color: currencyMsg.startsWith("Currency") ? "var(--status-success)" : "var(--status-danger)",
              margin: 0,
            }}
          >
            {currencyMsg}
          </p>
        )}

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
          keyExtractor={(row, index) => `${row.account_id}-${row.report_date}-${index}`}
          renderHeader={() => (
            <tr>
              <th>Account</th>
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
              <td>{row.account_name || row.external_account_key}</td>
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
          renderLoading={() => <tr><td colSpan={11} className="empty-cell">Loading...</td></tr>}
          renderEmpty={() => <tr><td colSpan={11} className="empty-cell">No data. Set dates and click Query.</td></tr>}
        />
      </div>
    </div>
  );
}
