"use client";

import { useRouter } from "next/navigation";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { IntegrationsAndRoadmapView } from "@/components/workspace/IntegrationsAndRoadmapView";
import { useAuth } from "@/context/AuthContext";

function IntegrationsContent() {
  const router = useRouter();
  const { user } = useAuth();

  if (!user) {
    return null;
  }

  return (
    <IntegrationsAndRoadmapView
      user={user}
      onNavigate={(path) => router.push(path)}
    />
  );
}

/**
 * Integrations & Upcoming Features route (`/integrations`).
 */
export default function IntegrationsPage() {
  return (
    <ProtectedRoute>
      <IntegrationsContent />
    </ProtectedRoute>
  );
}
