import { LandingPageLoader } from "@/components/public/landing-page-view";

export default function PublicLandingPage({
  params,
  searchParams,
}: {
  params: { slug: string };
  searchParams?: { funnel?: string; step?: string };
}) {
  const step = searchParams?.step ? parseInt(searchParams.step, 10) : 0;
  return (
    <LandingPageLoader
      slug={params.slug}
      funnelId={searchParams?.funnel}
      funnelStep={Number.isNaN(step) ? 0 : step}
    />
  );
}
