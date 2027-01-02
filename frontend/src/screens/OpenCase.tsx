"use client";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { useCase } from "@/api/hooks";
import { Problem } from "@/components/Page";
import { Shell } from "@/components/Shell";
import { casePath } from "@/lib/words";
import { OpenCaseWaiting } from "./skeletons/waiting";

/** Sends a case to the screen that its stage belongs to. */
export function OpenCase({ id }: { id: string }) {
  const router = useRouter();
  const { data, error, refetch } = useCase(id);
  useEffect(() => {
    if (data) router.replace(casePath(data));
  }, [data, router]);
  if (data || !error) return <OpenCaseWaiting />;
  return (
    <Shell page="cases">
      <Problem error={error} retry={() => void refetch()} />
    </Shell>
  );
}
