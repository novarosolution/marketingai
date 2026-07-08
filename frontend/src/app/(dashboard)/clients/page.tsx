import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/clients/clients-page"), "ClientsPage");

export default function Route() {
  return <Page />;
}
