"use client";

import { cn } from "@/lib/cn";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import type { EmptyPresetId } from "@/lib/module-guides";

type SortDir = "asc" | "desc";

interface Column<T> {
  key: string;
  header: React.ReactNode;
  render: (row: T) => React.ReactNode;
  className?: string;
  sortable?: boolean;
  sortKey?: string;
  /** Hide on mobile card (e.g. actions column) */
  hideMobile?: boolean;
}

export type TableDensity = "comfortable" | "compact";

interface TableProps<T> {
  columns: Column<T>[];
  data: T[];
  keyFn: (row: T) => string;
  emptyMessage?: string;
  emptyAction?: React.ReactNode;
  /** Rich first-run empty when table has no rows */
  emptyPreset?: EmptyPresetId;
  stickyHeader?: boolean;
  density?: TableDensity;
  rowHover?: boolean;
  sortKey?: string;
  sortDir?: SortDir;
  onSortChange?: (key: string, dir: SortDir) => void;
  className?: string;
  onRowClick?: (row: T) => void;
}

function SortIcon({ active, dir }: { active: boolean; dir?: SortDir }) {
  return (
    <svg
      className={cn("ml-1 inline h-3 w-3 shrink-0", active ? "text-accent-cyan" : "text-text-disabled")}
      viewBox="0 0 12 12"
      fill="none"
      aria-hidden
    >
      {!active && (
        <>
          <path d="M6 2.5v7M3.5 5 6 2.5 8.5 5" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" opacity="0.5" />
          <path d="M6 9.5v-7M3.5 7 6 9.5 8.5 7" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" opacity="0.5" />
        </>
      )}
      {active && dir === "asc" && (
        <path d="M6 3v6M3.5 6.5 6 9.5 8.5 6.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
      )}
      {active && dir === "desc" && (
        <path d="M6 9V3M3.5 5.5 6 2.5 8.5 5.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
      )}
    </svg>
  );
}

export function Table<T>({
  columns,
  data,
  keyFn,
  emptyMessage = "No data",
  emptyAction,
  emptyPreset,
  stickyHeader = false,
  density = "comfortable",
  rowHover = true,
  sortKey,
  sortDir = "desc",
  onSortChange,
  className,
  onRowClick,
}: TableProps<T>) {
  if (data.length === 0) {
    if (emptyPreset) {
      return (
        <ModuleEmptyState
          preset={emptyPreset}
          action={emptyAction}
          className="border-solid bg-navy-base/20"
        />
      );
    }
    return (
      <div className="rounded-card border border-dashed border-border-hairline bg-navy-deep/20 py-10 text-center">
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

  const mobileCols = columns.filter((c) => !c.hideMobile);

  return (
    <>
      {/* Mobile card fallback */}
      <div className="space-y-2 md:hidden" data-testid="table-mobile-cards">
        {data.map((row) => (
          <div
            key={keyFn(row)}
            role={onRowClick ? "button" : undefined}
            tabIndex={onRowClick ? 0 : undefined}
            onClick={onRowClick ? () => onRowClick(row) : undefined}
            onKeyDown={
              onRowClick
                ? (e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      onRowClick(row);
                    }
                  }
                : undefined
            }
            className={cn(
              "glass-card overflow-hidden text-sm",
              onRowClick && "cursor-pointer interactive-subtle hover:border-accent-royal/25"
            )}
          >
            {mobileCols.map((col, i) => (
              <div
                key={col.key}
                className={cn(
                  "flex items-start justify-between gap-3 px-3 py-2.5",
                  i > 0 && "border-t border-divider"
                )}
              >
                <span className="type-label shrink-0 pt-0.5">{col.header}</span>
                <span className="text-right type-body text-text-primary">{col.render(row)}</span>
              </div>
            ))}
          </div>
        ))}
      </div>

      {/* Desktop table */}
      <div className={cn("hidden overflow-x-auto rounded-card border border-border-hairline md:block", className)}>
        <table
          className={cn(
            "w-full text-left text-sm",
            stickyHeader && "table-sticky-head",
            density === "compact" ? "table-density-compact" : "table-density-comfortable"
          )}
        >
          <thead>
            <tr className="border-b border-divider bg-navy-raised/40">
              {columns.map((col) => {
                const key = col.sortKey ?? col.key;
                const isSorted = sortKey === key;
                const canSort = col.sortable && onSortChange;
                return (
                  <th
                    key={col.key}
                    scope="col"
                    className={cn("type-label px-4 py-3 text-left font-medium text-text-muted", col.className)}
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
                        className="interactive-subtle inline-flex items-center rounded-xs hover:text-text-primary active:scale-100"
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
            {data.map((row, rowIndex) => (
              <tr
                key={keyFn(row)}
                onClick={onRowClick ? () => onRowClick(row) : undefined}
                className={cn(
                  "border-b border-divider/60 transition-colors duration-fast",
                  rowHover && "hover:bg-navy-deep/35",
                  onRowClick && "cursor-pointer",
                  rowIndex % 2 === 1 && "bg-navy-deep/15"
                )}
              >
                {columns.map((col) => (
                  <td
                    key={col.key}
                    className={cn("px-4 type-body text-text-secondary", col.className)}
                  >
                    {col.render(row)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

export type { Column as TableColumn };
