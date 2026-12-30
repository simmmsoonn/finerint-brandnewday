import type { Metadata } from "next";
import { ResearchScreen } from "@/screens/Research";

export const metadata: Metadata = { title: "Research" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ResearchScreen key={id} id={id} />;
}
