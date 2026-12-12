"use client";

import { Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { GuestOnlyRoute } from "@/components/auth/ProtectedRoute";
import { LoginForm } from "@/components/auth/LoginForm";

function LoginContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const registeredSuccess = searchParams.get("registered") === "1";

  return (
    <GuestOnlyRoute onRedirect={(path) => router.replace(path)}>
      <LoginForm
        registeredSuccess={registeredSuccess}
        onSuccess={() => router.replace("/dashboard")}
        onNavigate={(path) => router.push(path)}
      />
    </GuestOnlyRoute>
  );
}

/**
 * Login route (`/login`).
 */
export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <LoginContent />
    </Suspense>
  );
}
