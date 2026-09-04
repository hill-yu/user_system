export function formatNumber(value: number, decimals = 0): string {
  return value.toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function formatRevenue(value: string | number): string {
  const num = typeof value === "string" ? parseFloat(value) : value;
  if (isNaN(num)) return "--";
  return num.toFixed(2);
}

export function formatEcpm(value: string | number): string {
  const num = typeof value === "string" ? parseFloat(value) : value;
  if (isNaN(num)) return "--";
  return num.toFixed(2);
}

export function formatPercent(value: string | number): string {
  const num = typeof value === "string" ? parseFloat(value) : value;
  if (!Number.isFinite(num)) return "--";
  return `${(num * 100).toFixed(2)}%`;
}

export function formatDate(isoString: string): string {
  if (!isoString) return "--";
  return isoString.slice(0, 10);
}

export function formatDatetime(isoString: string): string {
  if (!isoString) return "--";
  return isoString.replace("T", " ").slice(0, 19);
}
