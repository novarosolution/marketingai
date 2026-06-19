import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/workflows/workflows-page"), "WorkflowsPage");

export default function Route() {
  return <Page />;
}
