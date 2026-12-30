import type { Metadata } from "next";
import { NewCase } from "@/screens/NewCase";

export const metadata: Metadata = { title: "New case" };

export default function Page() {
  return <NewCase />;
}
