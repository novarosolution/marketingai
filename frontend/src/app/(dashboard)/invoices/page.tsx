import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/invoices/invoices-page"), "InvoicesPage");

export default function Route() {
  return <Page />;
}
