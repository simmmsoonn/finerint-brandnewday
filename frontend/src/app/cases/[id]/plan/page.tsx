import type { Metadata } from "next";
import { PlanScreen } from "@/screens/Plan";

export const metadata: Metadata = { title: "Plan" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <PlanScreen key={id} id={id} />;
}
