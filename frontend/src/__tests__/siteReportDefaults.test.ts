import { describe, expect, it } from "vitest";

import { resolveSiteReportDefaults } from "../lib/reportDefaults";

describe("resolveSiteReportDefaults", () => {
  const accounts = [
    {
      id: 10,
      external_account_key: "acc-10",
      account_name: "Account 10",
      network_code: null,
      status: "active",
      currency: "USD",
      display_currency: "HKD",
      default_display_timezone: "Asia/Shanghai",
      created_at: "2026-07-01T00:00:00Z",
      updated_at: "2026-07-01T00:00:00Z",
    },
  ];

  const sites = [
    {
      id: 21,
      account_id: 10,
      node_id: 3,
      site_name: "nnppw.com",
      status: "active",
      current_app_package_id: null,
      current_app_package_name: null,
      created_at: "2026-07-01T00:00:00Z",
      updated_at: "2026-07-01T00:00:00Z",
    },
  ];

  it("uses the selected site's account defaults when no account is selected", () => {
    expect(
      resolveSiteReportDefaults({
        accounts,
        sites,
        selectedAccountId: null,
        selectedSiteId: 21,
      }),
    ).toEqual({
      displayCurrency: "HKD",
      reportTimezone: "Asia/Shanghai",
    });
  });

  it("falls back to UTC and USD when neither account nor site is selected", () => {
    expect(
      resolveSiteReportDefaults({
        accounts,
        sites,
        selectedAccountId: null,
        selectedSiteId: null,
      }),
    ).toEqual({
      displayCurrency: "USD",
      reportTimezone: "UTC",
    });
  });
});
