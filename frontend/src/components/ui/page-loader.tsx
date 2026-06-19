import { PanelSkeleton } from "@/components/ui/skeleton";

/** Full-page loading state for code-split routes */
export function PageLoader() {
  return (
    <div
      className="space-y-6 animate-pulse motion-reduce:animate-none"
      role="status"
      aria-live="polite"
      aria-label="Loading page"
    >
      <PanelSkeleton rows={2} />
      <PanelSkeleton rows={6} />
    </div>
  );
}
