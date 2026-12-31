import type { Metadata } from "next";
import { EditorScreen } from "@/screens/editor/EditorScreen";

export const metadata: Metadata = { title: "Edit the report" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  return <EditorScreen id={(await params).id} />;
}
