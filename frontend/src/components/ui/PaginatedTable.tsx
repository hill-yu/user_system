import { useMemo, useState } from "react";
import "./PaginatedTable.css";

export interface PaginatedTableProps<T> {
  items: T[];
  pageSizeOptions?: number[];
  defaultPageSize?: number;
  renderHeader: () => React.ReactNode;
  renderRow: (item: T, index: number) => React.ReactNode;
  renderEmpty: () => React.ReactNode;
  renderLoading?: () => React.ReactNode;
  loading?: boolean;
  keyExtractor: (item: T, index: number) => string;
  className?: string;
}

export function PaginatedTable<T>({
  items,
  pageSizeOptions = [10, 20, 50],
  defaultPageSize = 10,
  renderHeader,
  renderRow,
  renderEmpty,
  renderLoading,
  loading = false,
  keyExtractor,
  className = "",
}: PaginatedTableProps<T>) {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(defaultPageSize);

  const totalPages = Math.max(1, Math.ceil(items.length / pageSize));
  const safePage = Math.min(page, totalPages);

  const pagedItems = useMemo(() => {
    const start = (safePage - 1) * pageSize;
    return items.slice(start, start + pageSize);
  }, [items, safePage, pageSize]);

  return (
    <div className={`paginated-table-wrapper ${className}`}>
      <table className="data-table">
        <thead>{renderHeader()}</thead>
        <tbody>
          {loading && renderLoading
            ? renderLoading()
            : items.length === 0
              ? renderEmpty()
              : pagedItems.map((item, i) => (
                  <tr key={keyExtractor(item, i)}>{renderRow(item, i)}</tr>
                ))}
        </tbody>
      </table>

      {items.length > 0 && (
        <div className="pagination-controls">
          <div className="pagination-info">
            Showing {(safePage - 1) * pageSize + 1}-
            {Math.min(safePage * pageSize, items.length)} of {items.length}
          </div>
          <div className="pagination-actions">
            <label className="page-size-label">
              Per page:
              <select
                className="page-size-select"
                value={pageSize}
                onChange={(e) => {
                  setPageSize(Number(e.target.value));
                  setPage(1);
                }}
              >
                {pageSizeOptions.map((size) => (
                  <option key={size} value={size}>
                    {size}
                  </option>
                ))}
              </select>
            </label>
            <button
              className="page-button"
              disabled={safePage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              Prev
            </button>
            <span className="page-indicator">{safePage} / {totalPages}</span>
            <button
              className="page-button"
              disabled={safePage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
