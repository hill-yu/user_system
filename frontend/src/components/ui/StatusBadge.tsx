export function StatusBadge({ status }: { status: string }) {
  const cls =
    status === "success" || status === "active"
      ? "status-badge status-success"
      : status === "failed" || status === "disabled" || status === "error"
        ? "status-badge status-danger"
        : status === "pending" || status === "running"
          ? "status-badge status-warning"
          : "status-badge status-neutral";
  return <span className={cls}>{status}</span>;
}
