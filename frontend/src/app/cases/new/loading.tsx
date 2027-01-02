"use client";
import { Shell } from "@/components/Shell";
import { NewCaseSkeleton } from "@/screens/skeletons/NewCaseSkeleton";

export default function Loading() {
  return (
    <Shell page="new-case">
      <NewCaseSkeleton />
    </Shell>
  );
}
