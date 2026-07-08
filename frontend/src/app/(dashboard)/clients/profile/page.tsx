import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(
  () => import("@/components/clients/client-profile-page"),
  "ClientProfilePage"
);

export default function Route() {
  return <Page />;
}
