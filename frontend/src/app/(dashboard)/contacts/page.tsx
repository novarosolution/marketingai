import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/crm/contacts-page"), "ContactsPage");

export default function Route() {
  return <Page />;
}
