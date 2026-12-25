import type { ReactNode } from "react";

export interface ColumnaTabla {
  id: string;
  label: string;
  align?: "left" | "right";
}

interface Props<T> {
  columns: ColumnaTabla[];
  rows: T[];
  gridClass: string;
  rowKey: (row: T) => string;
  renderRow: (row: T) => ReactNode;
  sortId?: string;
  sortDir?: "asc" | "desc";
  onSort?: (id: string) => void;
  empty?: ReactNode;
}

export default function DataTable<T>({
  columns,
  rows,
  gridClass,
  rowKey,
  renderRow,
  sortId,
  onSort,
  empty,
}: Props<T>) {
  return (
    <div className="data-table">
      <div className={`data-head ${gridClass}`} role="row">
        {columns.map((col) => (
          <button
            key={col.id}
            type="button"
            style={{ textAlign: col.align ?? "left" }}
            onClick={() => onSort?.(col.id)}
            aria-sort={sortId === col.id ? "other" : "none"}
          >
            {col.label}
          </button>
        ))}
      </div>
      {rows.length === 0 ? empty : rows.map((row) => (
        <div key={rowKey(row)}>{renderRow(row)}</div>
      ))}
    </div>
  );
}
