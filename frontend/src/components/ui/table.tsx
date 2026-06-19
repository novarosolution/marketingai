"use client";

import { cn } from "@/lib/cn";

type SortDir = "asc" | "desc";

interface Column<T> {
  key: string;
  header: React.ReactNode;
  render: (row: T) => React.ReactNode;
  className?: string;
  sortable?: boolean;
  sortKey?: string;
}

export type TableDensity = "comfortable" | "compact";

interface TableProps<T> {
  columns: Column<T>[];
  data: T[];
  keyFn: (row: T) => string;
  emptyMessage?: string;
  emptyAction?: React.ReactNode;
  stickyHeader?: boolean;
  density?: TableDensity;
  rowHover?: boolean;
  sortKey?: string;
  sortDir?: SortDir;
  onSortChange?: (key: string, dir: SortDir) => void;
  className?: string;
}

function SortIcon({ active, dir }: { active: boolean; dir?: SortDir }) {
  return (
    <span className="ml-1 inline-block text-[10px] opacity-60" aria-hidden>
      {active ? (dir === "asc" ? "↑" : "↓") : "↕"}
    </span>
  );
}

export function Table<T>({
  columns,
  data,
  keyFn,
  emptyMessage = "No data",
  emptyAction,
  stickyHeader = false,
  density = "comfortable",
  rowHover = true,
  sortKey,
  sortDir = "desc",
  onSortChange,
  className,
}: TableProps<T>) {
  if (data.length === 0) {
    return (
      <div className="py-8 text-center">
        <p className="type-body text-text-muted">{emptyMessage}</p>
        {emptyAction && <div className="mt-4">{emptyAction}</div>}
      </div>
    );
  }

  const handleSort = (col: Column<T>) => {
    if (!col.sortable || !onSortChange) return;
    const key = col.sortKey ?? col.key;
    const nextDir = sortKey === key && sortDir === "desc" ? "asc" : "desc";
    onSortChange(key, nextDir);
  };

  return (
    <div className={cn("overflow-x-auto", className)}>
      <table
        className={cn(
          "w-full text-left text-sm",
          stickyHeader && "table-sticky-head",
          density === "compact" ? "table-density-compact" : "table-density-comfortable"
        )}
      >
        <thead>
          <tr className="border-b border-divider type-micro uppercase tracking-wider text-text-muted">
            {columns.map((col) => {
              const key = col.sortKey ?? col.key;
              const isSorted = sortKey === key;
              const canSort = col.sortable && onSortChange;
              return (
                <th
                  key={col.key}
                  scope="col"
                  className={cn("px-3 font-medium", col.className)}
                  aria-sort={
                    canSort && isSorted
                      ? sortDir === "asc"
                        ? "ascending"
                        : "descending"
                      : canSort
                        ? "none"
                        : undefined
                  }
                >
                  {canSort ? (
                    <button
                      type="button"
                      onClick={() => handleSort(col)}
                      className="interactive-subtle inline-flex items-center rounded-xs px-0.5 hover:text-text-primary active:scale-100"
                    >
                      {col.header}
                      <SortIcon active={isSorted} dir={isSorted ? sortDir : undefined} />
                    </button>
                  ) : (
                    col.header
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {data.map((row) => (
            <tr
              key={keyFn(row)}
              className={cn(
                "border-b border-divider/60 transition-colors duration-fast",
                rowHover && "hover:bg-navy-deep/40"
              )}
            >
              {columns.map((col) => (
                <td
                  key={col.key}
                  className={cn("px-3 text-text-secondary", col.className)}
                >
                  {col.render(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export type { Column as TableColumn };
