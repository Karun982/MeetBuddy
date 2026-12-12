import { useEffect, useState } from "react";
import { AuthSplitLayout } from "../frontend/src/components/auth/AuthSplitLayout";
import { LoginForm, LoginFormValues } from "../frontend/src/components/auth/LoginForm";
import { ProfileView } from "../frontend/src/components/auth/ProfileView";
import {
  GuestOnlyRoute,
  ProtectedRoute,
} from "../frontend/src/components/auth/ProtectedRoute";
import {
  RegisterForm,
  RegisterFormValues,
} from "../frontend/src/components/auth/RegisterForm";
import { BackendHealthChecker } from "../frontend/src/components/dev/BackendHealthChecker";
import { LandingPage } from "../frontend/src/components/landing/LandingPage";
import { TasksDashboardContainer } from "../frontend/src/components/action-items/TasksDashboardContainer";
import { DashboardContainer } from "../frontend/src/components/meetings/DashboardContainer";
import { MeetingDetailContainer } from "../frontend/src/components/meetings/MeetingDetailContainer";
import { SettingsPlaceholderView } from "../frontend/src/components/settings/SettingsPlaceholderView";
import { AuthProvider, useAuth } from "../frontend/src/context/AuthContext";
import { ToastProvider } from "../frontend/src/context/ToastContext";

type PreviewRoute =
  | { kind: "landing" }
  | { kind: "login" }
  | { kind: "register" }
  | { kind: "dashboard" }
  | { kind: "tasks" }
  | { kind: "meeting-detail"; meetingId: string }
  | { kind: "profile" }
  | { kind: "settings" }
  | { kind: "dev-health" };

function resolveRoute(rawPath: string): PreviewRoute {
  const pathname = rawPath.split("#")[0]?.split("?")[0] || "/";
  if (pathname === "/login") {
    return { kind: "login" };
  }
  if (pathname === "/register") {
    return { kind: "register" };
  }
  if (pathname === "/dashboard") {
    return { kind: "dashboard" };
  }
  if (pathname === "/tasks") {
    return { kind: "tasks" };
  }
  if (pathname.startsWith("/meetings/")) {
    const meetingId = decodeURIComponent(pathname.slice("/meetings/".length));
    if (meetingId) {
      return { kind: "meeting-detail", meetingId };
    }
  }
  if (pathname === "/profile") {
    return { kind: "profile" };
  }
  if (pathname === "/settings") {
    return { kind: "settings" };
  }
  if (pathname === "/dev/health") {
    return { kind: "dev-health" };
  }
  return { kind: "landing" };
}

function AppRouter() {
  const { user, register, login, logout, updateProfile } = useAuth();
  const [route, setRoute] = useState<PreviewRoute>(() =>
    typeof window !== "undefined"
      ? resolveRoute(window.location.pathname)
      : { kind: "landing" }
  );
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);
  const [infoBanner, setInfoBanner] = useState<string | null>(null);

  useEffect(() => {
    const handlePopState = () => {
      setRoute(resolveRoute(window.location.pathname));
      setServerError(null);
      setInfoBanner(null);
    };
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  const navigate = (path: string, banner: string | null = null) => {
    window.history.pushState({}, "", path);
    setRoute(resolveRoute(path));
    setServerError(null);
    setInfoBanner(banner);
  };

  if (route.kind === "dev-health") {
    return <BackendHealthChecker onBackToLanding={() => navigate("/")} />;
  }

  if (route.kind === "login") {
    const handleLogin = async (values: LoginFormValues) => {
      setServerError(null);
      setInfoBanner(null);
      setIsSubmitting(true);
      try {
        await login(values);
        navigate("/dashboard");
      } catch (error) {
        setServerError(
          error instanceof Error
            ? error.message
            : "Sign in failed. Please check your credentials."
        );
      } finally {
        setIsSubmitting(false);
      }
    };

    return (
      <GuestOnlyRoute onRedirect={(path) => navigate(path)}>
        <AuthSplitLayout
          title="Automate your meeting notes"
          subtitle="Transcribe, summarize, and get insights from every conversation."
          onNavigate={navigate}
        >
          <LoginForm
            onSubmit={handleLogin}
            isSubmitting={isSubmitting}
            serverError={serverError}
            infoBanner={infoBanner}
            onSwitchToRegister={() => navigate("/register")}
          />
        </AuthSplitLayout>
      </GuestOnlyRoute>
    );
  }

  if (route.kind === "register") {
    const handleRegister = async (values: RegisterFormValues) => {
      setServerError(null);
      setIsSubmitting(true);
      try {
        await register(values);
        navigate(
          "/login",
          "Account created successfully! Sign in with your credentials."
        );
      } catch (error) {
        setServerError(
          error instanceof Error
            ? error.message
            : "Could not create your account. Please try again."
        );
      } finally {
        setIsSubmitting(false);
      }
    };

    return (
      <GuestOnlyRoute onRedirect={(path) => navigate(path)}>
        <AuthSplitLayout
          title="Create your MeetBuddy account"
          subtitle="Start turning meetings into searchable notes and action items."
          onNavigate={navigate}
        >
          <RegisterForm
            onSubmit={handleRegister}
            isSubmitting={isSubmitting}
            serverError={serverError}
            onSwitchToLogin={() => navigate("/login")}
          />
        </AuthSplitLayout>
      </GuestOnlyRoute>
    );
  }

  if (route.kind === "dashboard") {
    return (
      <ProtectedRoute onRedirect={(path) => navigate(path)}>
        <DashboardContainer
          onNavigate={navigate}
          onLoggedOut={() => navigate("/login")}
        />
      </ProtectedRoute>
    );
  }

  if (route.kind === "tasks") {
    return (
      <ProtectedRoute onRedirect={(path) => navigate(path)}>
        <TasksDashboardContainer
          onNavigate={navigate}
          onLoggedOut={() => navigate("/login")}
        />
      </ProtectedRoute>
    );
  }

  if (route.kind === "meeting-detail") {
    return (
      <ProtectedRoute onRedirect={(path) => navigate(path)}>
        <MeetingDetailContainer
          meetingId={route.meetingId}
          onNavigate={navigate}
          onLoggedOut={() => navigate("/login")}
        />
      </ProtectedRoute>
    );
  }

  if (route.kind === "profile") {
    return (
      <ProtectedRoute onRedirect={(path) => navigate(path)}>
        {user ? (
          <ProfileView
            user={user}
            onUpdateFullName={async (fullName) => {
              await updateProfile({ full_name: fullName });
            }}
            onNavigate={navigate}
            onLogout={async () => {
              await logout();
              navigate("/login");
            }}
            onNavigateHome={() => navigate("/")}
          />
        ) : null}
      </ProtectedRoute>
    );
  }

  if (route.kind === "settings") {
    return (
      <ProtectedRoute onRedirect={(path) => navigate(path)}>
        {user ? (
          <SettingsPlaceholderView
            user={user}
            onNavigate={navigate}
            onLogout={async () => {
              await logout();
              navigate("/login");
            }}
          />
        ) : null}
      </ProtectedRoute>
    );
  }

  return (
    <LandingPage
      onOpenDevHealth={() => navigate("/dev/health")}
      onNavigate={navigate}
    />
  );
}

/**
 * Root preview entry wrapped in `AuthProvider`, sharing the exact same
 * AuthContext, route guards, landing, auth, and Phase 3 meeting components as Next.js.
 */
export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <AppRouter />
      </ToastProvider>
    </AuthProvider>
  );
}
