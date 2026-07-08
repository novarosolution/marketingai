import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/forms/landing-pages-page"), "LandingPagesPage");

export default function Route() {
  return <Page />;
}
