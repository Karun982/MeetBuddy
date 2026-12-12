import type { Metadata } from "next";
import { DM_Sans, Inter } from "next/font/google";
import "@/styles/globals.css";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { ToastProvider } from "@/context/ToastContext";

const dmSans = DM_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-display",
});

const inter = Inter({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-sans",
});

export const metadata: Metadata = {
  title: "MeetBuddy | Your AI Teammate For Meetings",
  description:
    "MeetBuddy turns conversations into searchable meeting notes, action items, and summaries automatically.",
};

/**
 * Root Next.js App Router layout.
 * Loads Fireflies-style DM Sans (headings) + Inter (body) Google Fonts
 * and wraps every page inside ThemeProvider, AuthProvider, and ToastProvider.
 */
export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${dmSans.variable} ${inter.variable}`}>
      <body className="antialiased bg-[#111114] text-[#FAFAFA]">
        <ThemeProvider>
          <AuthProvider>
            <ToastProvider>{children}</ToastProvider>
          </AuthProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
