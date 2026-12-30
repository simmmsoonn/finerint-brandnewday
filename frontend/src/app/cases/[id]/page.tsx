import { OpenCase } from "@/screens/OpenCase";

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  return <OpenCase id={(await params).id} />;
}
