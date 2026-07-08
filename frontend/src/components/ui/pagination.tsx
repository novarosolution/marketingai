import { Btn } from "@/components/ui/btn";
import { cn } from "@/lib/cn";

export function Pagination({
  page,
  pageSize,
  total,
  onPageChange,
  className,
}: {
  page: number;
  pageSize: number;
  total: number;
  onPageChange: (page: number) => void;
  className?: string;
}) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const from = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const to = Math.min(page * pageSize, total);

  if (totalPages <= 1 && total <= pageSize) return null;

  return (
    <nav
      aria-label="Pagination"
      className={cn("flex flex-wrap items-center justify-between gap-3 type-caption", className)}
    >
      <p className="text-text-muted">
        {from}–{to} of {total}
      </p>
      <div className="flex items-center gap-1">
        <Btn
          variant="ghost"
          className="px-2 py-1 text-xs"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          aria-label="Previous page"
        >
          Prev
        </Btn>
        <span className="px-2 tabular-nums text-text-secondary">
          {page} / {totalPages}
        </span>
        <Btn
          variant="ghost"
          className="px-2 py-1 text-xs"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
          aria-label="Next page"
        >
          Next
        </Btn>
      </div>
    </nav>
  );
}
