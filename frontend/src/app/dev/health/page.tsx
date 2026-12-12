import { BackendHealthChecker } from "@/components/dev/BackendHealthChecker";

/**
 * Dedicated development route (`/dev/health`) to verify Next.js <-> FastAPI
 * communication without adding developer chrome to the main landing page.
 */
export default function DevHealthPage() {
  return <BackendHealthChecker />;
}
