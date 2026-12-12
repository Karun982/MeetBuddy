"use client";

import { useRouter } from "next/navigation";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { DashboardContainer } from "@/components/meetings/DashboardContainer";

/**
 * Dedicated Meetings Library route (`/meetings`).
 */
export default function MeetingsPage() {
  const router = useRouter();

  return (
    <ProtectedRoute>
      <DashboardContainer
        mode="meetings"
        onNavigate={(path) => router.push(path)}
        onLoggedOut={() => router.replace("/login")}
      />
    </ProtectedRoute>
  );
}
