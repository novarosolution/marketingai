import dynamic from "next/dynamic";
import type { ComponentType } from "react";
import { PageLoader } from "@/components/ui/page-loader";

type ModuleWithExport = Record<string, ComponentType<object>>;

/**
 * Code-split a page component from a module barrel export.
 * Defaults to client-only render for heavy interactive pages.
 */
export function lazyPage<M extends ModuleWithExport>(
  factory: () => Promise<M>,
  exportName: keyof M & string,
  options?: { ssr?: boolean }
): ComponentType {
  return dynamic(
    () =>
      factory().then((mod) => ({
        default: mod[exportName] as ComponentType,
      })),
    {
      loading: () => <PageLoader />,
      ssr: options?.ssr ?? false,
    }
  );
}
