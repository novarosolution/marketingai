import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/tasks/tasks-page"), "TasksPage");

export default function Route() {
  return <Page />;
}
