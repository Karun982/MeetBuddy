"use client";

import { useRouter } from "next/navigation";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { TasksDashboardContainer } from "@/components/action-items/TasksDashboardContainer";

/**
 * Protected Centralized To-Do / Tasks Dashboard route (`/tasks`).
 * Redirects unauthenticated visitors to `/login`.
 */
export default function TasksPage() {
  const router = useRouter();

  return (
    <ProtectedRoute onRedirect={(path) => router.replace(path)}>
      <TasksDashboardContainer
        onNavigate={(path) => router.push(path)}
        onLoggedOut={() => router.replace("/login")}
      />
    </ProtectedRoute>
  );
}
