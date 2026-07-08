import dynamic from "next/dynamic";

const ReadinessPage = dynamic(
  () => import("@/components/founder/readiness-page").then((m) => m.ReadinessPage),
  { ssr: false }
);

export default function Page() {
  return <ReadinessPage />;
}
