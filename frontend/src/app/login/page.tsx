import type { Metadata } from "next";
import { Suspense } from "react";
import { Login } from "@/screens/Login";
import { LoginSkeleton } from "@/screens/skeletons/LoginSkeleton";

export const metadata: Metadata = { title: "Sign in" };

export default function Page() {
  return (
    <Suspense fallback={<LoginSkeleton />}>
      <Login />
    </Suspense>
  );
}
