import { BookingPage } from "@/components/public/booking-page";

export default function PublicBookingRoute({
  params,
}: {
  params: { slug: string };
}) {
  return <BookingPage slug={params.slug} />;
}
