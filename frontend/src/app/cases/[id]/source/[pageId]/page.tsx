import type { Metadata } from "next";
import { Suspense } from "react";
import { SourceScreen } from "@/screens/Source";

export const metadata: Metadata = { title: "Source" };

export default async function Page({ params }: { params: Promise<{ id: string; pageId: string }> }) {
  const { id, pageId } = await params;
  return (
    <Suspense>
      <SourceScreen id={id} pageId={pageId} />
    </Suspense>
  );
}
