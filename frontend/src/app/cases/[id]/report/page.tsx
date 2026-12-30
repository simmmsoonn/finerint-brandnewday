import type { Metadata } from "next";
import { Suspense } from "react";
import { ReportScreen } from "@/screens/report/ReportScreen";

export const metadata: Metadata = { title: "Report" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <Suspense>
      <ReportScreen key={id} id={id} />
    </Suspense>
  );
}
