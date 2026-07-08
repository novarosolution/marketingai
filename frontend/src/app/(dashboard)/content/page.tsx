import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/content/content-planner-page"), "ContentPlannerPage");

export default function Route() {
  return <Page />;
}
