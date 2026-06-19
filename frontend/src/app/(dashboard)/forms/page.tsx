import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/forms/forms-page"), "FormsPage");

export default function Route() {
  return <Page />;
}
