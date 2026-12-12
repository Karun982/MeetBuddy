"use client";

import { useRouter } from "next/navigation";
import { GuestOnlyRoute } from "@/components/auth/ProtectedRoute";
import { RegisterForm } from "@/components/auth/RegisterForm";

/**
 * Registration route (`/register`).
 */
export default function RegisterPage() {
  const router = useRouter();

  return (
    <GuestOnlyRoute onRedirect={(path) => router.replace(path)}>
      <RegisterForm
        onSuccess={() => router.push("/login?registered=1")}
        onNavigate={(path) => router.push(path)}
      />
    </GuestOnlyRoute>
  );
}
