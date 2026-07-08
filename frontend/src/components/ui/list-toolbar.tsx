"use client";

import { useMemo } from "react";
import { Btn } from "@/components/ui/btn";
import { Input, Select } from "@/components/ui/input";
import { cn } from "@/lib/cn";
import type { TableDensity } from "@/components/ui/table";

export type ListFilter = {
  id: string;
  label: string;
  value: string;
  options: { value: string; label: string }[];
  onChange: (value: string) => void;
};

export type ListSortOption = {
  value: string;
  label: string;
};

export type ListViewMode = "list" | "grid" | "kanban";

const VIEW_LABELS: Record<ListViewMode, string> = {
  list: "List",
  grid: "Grid",
  kanban: "Board",
};

export function ListToolbar({
  search,
  onSearchChange,
  searchPlaceholder = "Search…",
  filters = [],
  sort,
  sortOptions = [],
  onSortChange,
  savedViews,
  activeViewId,
  onViewChange,
  onSaveView,
  bulkActions,
  selectedCount = 0,
  viewMode,
  onViewModeChange,
  viewModes,
  density,
  onDensityChange,
  className,
  testId,
}: {
  search?: string;
  onSearchChange?: (value: string) => void;
  searchPlaceholder?: string;
  filters?: ListFilter[];
  sort?: string;
  sortOptions?: ListSortOption[];
  onSortChange?: (value: string) => void;
  savedViews?: { id: string; name: string }[];
  activeViewId?: string | null;
  onViewChange?: (id: string | null) => void;
  onSaveView?: () => void;
  bulkActions?: React.ReactNode;
  selectedCount?: number;
  viewMode?: ListViewMode;
  onViewModeChange?: (mode: ListViewMode) => void;
  viewModes?: ListViewMode[];
  density?: TableDensity;
  onDensityChange?: (density: TableDensity) => void;
  className?: string;
  testId?: string;
}) {
  const showSavedViews =
    savedViews && savedViews.length > 0 && onViewChange;

  const modes = viewModes ?? (Object.keys(VIEW_LABELS) as ListViewMode[]);

  const viewSelectValue = useMemo(
    () => activeViewId ?? "",
    [activeViewId]
  );

  const filterList = Array.isArray(filters) ? filters : [];

  return (
    <div
      className={cn("space-y-3", className)}
      data-testid={testId ?? "list-toolbar"}
    >
      <div className="flex flex-col gap-3 lg:flex-row lg:flex-wrap lg:items-center">
        {onSearchChange !== undefined && (
          <Input
            type="search"
            value={search ?? ""}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder={searchPlaceholder}
            aria-label="Search list"
            className="min-w-[200px] flex-1"
          />
        )}
        {filterList.map((f) => (
          <Select
            key={f.id}
            value={f.value}
            onChange={(e) => f.onChange(e.target.value)}
            aria-label={f.label}
            className="w-full sm:w-auto sm:min-w-[140px]"
          >
            {f.options.map((o) => (
              <option key={o.value || "__all"} value={o.value}>
                {o.label}
              </option>
            ))}
          </Select>
        ))}
        {sortOptions.length > 0 && onSortChange && (
          <Select
            value={sort ?? sortOptions[0]?.value}
            onChange={(e) => onSortChange(e.target.value)}
            aria-label="Sort list"
            className="w-full sm:w-auto sm:min-w-[140px]"
          >
            {sortOptions.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </Select>
        )}
        {showSavedViews && (
          <Select
            value={viewSelectValue}
            onChange={(e) =>
              onViewChange(e.target.value === "" ? null : e.target.value)
            }
            aria-label="Saved views"
            className="w-full sm:w-auto sm:min-w-[160px]"
          >
            <option value="">Default view</option>
            {savedViews.map((v) => (
              <option key={v.id} value={v.id}>
                {v.name}
              </option>
            ))}
          </Select>
        )}
        {onSaveView && (
          <Btn variant="ghost" className="text-xs shrink-0" onClick={onSaveView}>
            Save view
          </Btn>
        )}
        {onViewModeChange && viewMode && (
          <div
            className="inline-flex rounded-full border border-border-hairline bg-navy-deep/60 p-0.5"
            role="group"
            aria-label="View mode"
          >
            {(modes).map((mode) => (
              <button
                key={mode}
                type="button"
                onClick={() => onViewModeChange(mode)}
                className={cn(
                  "interactive rounded-full px-2.5 py-1 type-micro active:scale-100",
                  viewMode === mode
                    ? "bg-accent-royal/20 text-text-primary"
                    : "text-text-muted hover:text-text-secondary"
                )}
                aria-pressed={viewMode === mode}
              >
                {VIEW_LABELS[mode]}
              </button>
            ))}
          </div>
        )}
        {onDensityChange && density && (
          <div
            className="inline-flex rounded-full border border-border-hairline bg-navy-deep/60 p-0.5"
            role="group"
            aria-label="Table density"
          >
            {(["comfortable", "compact"] as TableDensity[]).map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => onDensityChange(d)}
                className={cn(
                  "interactive rounded-full px-2.5 py-1 type-micro capitalize active:scale-100",
                  density === d
                    ? "bg-accent-royal/20 text-text-primary"
                    : "text-text-muted hover:text-text-secondary"
                )}
                aria-pressed={density === d}
              >
                {d}
              </button>
            ))}
          </div>
        )}
      </div>
      {selectedCount > 0 && bulkActions && (
        <div
          className="flex flex-wrap items-center gap-2 rounded-card border border-accent-cyan/30 bg-accent-cyan/5 px-3 py-2"
          role="status"
        >
          <span className="type-caption text-text-secondary">
            {selectedCount} selected
          </span>
          {bulkActions}
        </div>
      )}
    </div>
  );
}
