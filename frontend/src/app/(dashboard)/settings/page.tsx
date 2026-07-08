import { Suspense } from "react";
import { lazyPage } from "@/lib/lazy-page";
import { PageLoader } from "@/components/ui/page-loader";

const SettingsPage = lazyPage(
  () => import("@/components/settings/settings-page"),
  "SettingsPage"
);

export default function Route() {
  return (
    <Suspense fallback={<PageLoader />}>
      <SettingsPage />
    </Suspense>
  );
}
