import { cn } from "@/lib/cn";

interface Column<T> {
  key: string;
  header: React.ReactNode;
  render: (row: T) => React.ReactNode;
  className?: string;
}

interface TableProps<T> {
  columns: Column<T>[];
  data: T[];
  keyFn: (row: T) => string;
  emptyMessage?: string;
  emptyAction?: React.ReactNode;
}

export function Table<T>({
  columns,
  data,
  keyFn,
  emptyMessage = "No data",
  emptyAction,
}: TableProps<T>) {
  if (data.length === 0) {
    return (
      <div className="py-8 text-center">
        <p className="text-sm text-text-muted">{emptyMessage}</p>
        {emptyAction && <div className="mt-4">{emptyAction}</div>}
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-border-hairline text-xs uppercase tracking-wider text-text-muted">
            {columns.map((col) => (
              <th key={col.key} className={cn("px-3 py-3 font-medium", col.className)}>
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.map((row) => (
            <tr
              key={keyFn(row)}
              className="border-b border-border-hairline/60 transition-colors hover:bg-navy-deep/30"
            >
              {columns.map((col) => (
                <td key={col.key} className={cn("px-3 py-3 text-text-secondary", col.className)}>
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
