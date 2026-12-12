"use client";

import { useRouter } from "next/navigation";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { SettingsPlaceholderView } from "@/components/settings/SettingsPlaceholderView";
import { useAuth } from "@/context/AuthContext";

function SettingsContent() {
  const router = useRouter();
  const { user, logout } = useAuth();

  if (!user) {
    return null;
  }

  return (
    <SettingsPlaceholderView
      user={user}
      onNavigate={(path) => router.push(path)}
      onLogout={async () => {
        await logout();
        router.replace("/login");
      }}
    />
  );
}

/**
 * Protected workspace settings route (`/settings`).
 */
export default function SettingsPage() {
  const router = useRouter();

  return (
    <ProtectedRoute onRedirect={(path) => router.replace(path)}>
      <SettingsContent />
    </ProtectedRoute>
  );
}
