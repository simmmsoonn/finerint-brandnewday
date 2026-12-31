import type { Metadata } from "next";
import { Cases } from "@/screens/Cases";

export const metadata: Metadata = { title: "My cases" };

export default function Page() {
  return <Cases />;
}
