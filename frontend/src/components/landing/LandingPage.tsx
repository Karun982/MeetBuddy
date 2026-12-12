"use client";

import { useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { AwardsAndTestimonialsSection } from "./AwardsAndTestimonialsSection";
import { ComingSoonModal } from "./ComingSoonModal";
import { FeaturesCarouselSection } from "./FeaturesCarouselSection";
import { Footer } from "./Footer";
import { HeroSection } from "./HeroSection";
import { MeetingShowcaseSection } from "./MeetingShowcaseSection";
import { MetricsAndIntegrationsSection } from "./MetricsAndIntegrationsSection";
import { Navbar } from "./Navbar";
import { SecurityAndCtaSection } from "./SecurityAndCtaSection";

interface LandingPageProps {
  onOpenDevHealth?: () => void;
  onNavigate?: (path: string) => void;
}

const AUTH_CTA_ACTIONS = new Set(["Get Started", "Get Started For Free"]);

/**
 * MeetBuddy Landing Page modeled on fireflies.ai's dark-first design:
 * Pure black (#000000) canvas, #171819 showcase cards, hairline #ffffff14 borders,
 * #7A5AF8 primary violet CTAs, and twilight/emerald gradient accents.
 */
export function LandingPage({ onOpenDevHealth, onNavigate }: LandingPageProps = {}) {
  const { isAuthenticated } = useAuth();
  const [activeModalFeature, setActiveModalFeature] = useState<string | null>(null);

  const navigateTo = (destination: string) => {
    if (onNavigate) {
      onNavigate(destination);
    } else if (typeof window !== "undefined") {
      window.location.assign(destination);
    }
  };

  const handlePrimaryAction = (featureName: string) => {
    if (featureName === "Login") {
      navigateTo(isAuthenticated ? "/dashboard" : "/login");
      return;
    }

    if (AUTH_CTA_ACTIONS.has(featureName)) {
      navigateTo(isAuthenticated ? "/dashboard" : "/register");
      return;
    }

    setActiveModalFeature(featureName);
  };

  return (
    <div className="min-h-screen bg-black text-[#FAFAFA]">
      <Navbar onPrimaryAction={handlePrimaryAction} />

      <main>
        <HeroSection onPrimaryAction={handlePrimaryAction} />
        <MeetingShowcaseSection onPrimaryAction={handlePrimaryAction} />
        <FeaturesCarouselSection />
        <MetricsAndIntegrationsSection onPrimaryAction={handlePrimaryAction} />
        <AwardsAndTestimonialsSection />
        <SecurityAndCtaSection onPrimaryAction={handlePrimaryAction} />
      </main>

      <Footer
        onFooterAction={setActiveModalFeature}
        onOpenDevHealth={onOpenDevHealth}
      />

      <ComingSoonModal
        featureName={activeModalFeature}
        onClose={() => setActiveModalFeature(null)}
      />
    </div>
  );
}
