"use client";

import { useRouter } from "next/navigation";
import { ProfileView } from "@/components/auth/ProfileView";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { useAuth } from "@/context/AuthContext";

function ProfileContent() {
  const router = useRouter();
  const { user, updateProfile, logout } = useAuth();

  if (!user) {
    return null;
  }

  return (
    <ProfileView
      user={user}
      onUpdateFullName={async (fullName) => {
        await updateProfile({ full_name: fullName });
      }}
      onNavigate={(path) => router.push(path)}
      onLogout={async () => {
        await logout();
        router.replace("/login");
      }}
    />
  );
}

/**
 * Protected user profile route (`/profile`).
 * Wrapped in `<ProtectedRoute>` so unauthenticated users are redirected to `/login`.
 */
export default function ProfilePage() {
  const router = useRouter();

  return (
    <ProtectedRoute onRedirect={(path) => router.replace(path)}>
      <ProfileContent />
    </ProtectedRoute>
  );
}
