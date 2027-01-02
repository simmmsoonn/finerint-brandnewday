import type { Metadata } from "next";
import { Suspense } from "react";
import { SourceScreen } from "@/screens/Source";
import { SourceWaiting } from "@/screens/skeletons/waiting";

export const metadata: Metadata = { title: "Source" };

export default async function Page({ params }: { params: Promise<{ id: string; pageId: string }> }) {
  const { id, pageId } = await params;
  return (
    <Suspense fallback={<SourceWaiting />}>
      <SourceScreen id={id} pageId={pageId} />
    </Suspense>
  );
}
