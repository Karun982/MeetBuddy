"use client";

import { useRouter } from "next/navigation";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { DashboardContainer } from "@/components/meetings/DashboardContainer";

/**
 * Protected Meeting Dashboard route (`/dashboard`).
 * Redirects unauthenticated visitors to `/login`.
 */
export default function DashboardPage() {
  const router = useRouter();

  return (
    <ProtectedRoute onRedirect={(path) => router.replace(path)}>
      <DashboardContainer
        onNavigate={(path) => router.push(path)}
        onLoggedOut={() => router.replace("/login")}
      />
    </ProtectedRoute>
  );
}
