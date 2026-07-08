import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/inbox/inbox-page"), "InboxPage");

export default function Route() {
  return <Page />;
}
