import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/personal/personal-page"), "PersonalPage");

export default function Route() {
  return <Page />;
}
