import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/reviews/reviews-page"), "ReviewsPage");

export default function Route() {
  return <Page />;
}
