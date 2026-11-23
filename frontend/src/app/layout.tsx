/**
 * Rentillect — Root Layout & Typography Setup (Phase 1 / Design System)
 *
 * Loads Plus Jakarta Sans (architectural display/headings) and IBM Plex Sans
 * (institutional body & form legibility) via `next/font/google`.
 */

import type { Metadata } from "next";
import { IBM_Plex_Sans, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";

const plusJakarta = Plus_Jakarta_Sans({
  variable: "--font-display",
  subsets: ["latin"],
  weight: ["500", "600", "700"],
});

const ibmPlexSans = IBM_Plex_Sans({
  variable: "--font-body",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
});

export const metadata: Metadata = {
  title: "Rentillect — Pakistani Rental Lifecycle & Legal Compliance",
  description:
    "AI-powered Pakistani property rental, CNIC verification, 11-month Kiraya Nama compliance, and lease intelligence platform.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${plusJakarta.variable} ${ibmPlexSans.variable}`}>
      <body className="min-h-screen bg-background text-foreground antialiased selection:bg-[#0F3D2E] selection:text-white">
        {children}
      </body>
    </html>
  );
}
