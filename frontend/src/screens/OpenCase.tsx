"use client";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { useCase } from "@/api/hooks";
import { Loading, Problem } from "@/components/Page";
import { Shell } from "@/components/Shell";
import { casePath } from "@/lib/words";

/** Sends a case to the screen that its stage belongs to. */
export function OpenCase({ id }: { id: string }) {
  const router = useRouter();
  const { data, error, refetch } = useCase(id);
  useEffect(() => {
    if (data) router.replace(casePath(data));
  }, [data, router]);
  return (
    <Shell page="cases" current={data}>
      {error && !data ? <Problem error={error} retry={() => void refetch()} /> : <Loading words="Opening the case…" />}
    </Shell>
  );
}
