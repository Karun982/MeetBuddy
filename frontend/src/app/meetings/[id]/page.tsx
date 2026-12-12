"use client";

import { useParams, useRouter } from "next/navigation";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { MeetingDetailContainer } from "@/components/meetings/MeetingDetailContainer";

/**
 * Protected Meeting Details route (`/meetings/[id]`).
 * Redirects unauthenticated visitors to `/login`.
 */
export default function MeetingDetailPage() {
  const router = useRouter();
  const params = useParams<{ id?: string | string[] }>();
  const rawId = params?.id;
  const meetingId = Array.isArray(rawId) ? rawId[0] ?? "" : rawId ?? "";

  return (
    <ProtectedRoute onRedirect={(path) => router.replace(path)}>
      <MeetingDetailContainer
        meetingId={meetingId}
        onNavigate={(path) => router.push(path)}
        onLoggedOut={() => router.replace("/login")}
      />
    </ProtectedRoute>
  );
}
