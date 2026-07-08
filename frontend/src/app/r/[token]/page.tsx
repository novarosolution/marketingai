import { ReportSharePage } from "@/components/public/report-share-page";

export default function PublicReportRoute({ params }: { params: { token: string } }) {
  return <ReportSharePage token={params.token} />;
}
