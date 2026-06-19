import { lazyPage } from "@/lib/lazy-page";

const Page = lazyPage(() => import("@/components/appointments/appointments-page"), "AppointmentsPage");

export default function Route() {
  return <Page />;
}
