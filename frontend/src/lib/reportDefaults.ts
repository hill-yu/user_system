import type { ManagedAccountResource, ManagedSiteResource } from "../types/api";

interface ResolveSiteReportDefaultsParams {
  accounts: ManagedAccountResource[];
  sites: ManagedSiteResource[];
  selectedAccountId: number | null;
  selectedSiteId: number | null;
}

export function resolveSiteReportDefaults({
  accounts,
  sites,
  selectedAccountId,
  selectedSiteId,
}: ResolveSiteReportDefaultsParams): {
  displayCurrency: string;
  reportTimezone: string;
} {
  const effectiveAccountId =
    selectedAccountId ?? sites.find((site) => site.id === selectedSiteId)?.account_id ?? null;
  const account = accounts.find((item) => item.id === effectiveAccountId);

  return {
    displayCurrency: account?.display_currency || "USD",
    reportTimezone: account?.default_display_timezone || "UTC",
  };
}
