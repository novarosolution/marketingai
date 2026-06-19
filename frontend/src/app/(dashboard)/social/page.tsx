import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/social/social-page"), "SocialPage");

export default function Route() {
  return <Page />;
}
