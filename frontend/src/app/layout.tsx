/**
 * Rentillect — Root Layout & Typography Setup (Civic Navy & Multani Cobalt)
 *
 * Loads Sora (architectural display/headings), Public Sans (institutional body,
 * forms, and tabular data), and JetBrains Mono (CNICs, IBANs, clause numbers,
 * and PII redaction tokens) via `next/font/google`.
 */

import type { Metadata } from "next";
import { JetBrains_Mono, Public_Sans, Sora } from "next/font/google";
import { QueryProvider } from "@/components/providers/QueryProvider";
import "./globals.css";

const sora = Sora({
  variable: "--font-display",
  subsets: ["latin"],
  display: "swap",
});

const publicSans = Public_Sans({
  variable: "--font-body",
  subsets: ["latin"],
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  variable: "--font-code",
  subsets: ["latin"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "Rentillect — Pakistani Rental Lifecycle & Legal Compliance",
  description:
    "AI-powered Pakistani property rental, CNIC verification, flexible-term lease compliance, and lease intelligence platform.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${sora.variable} ${publicSans.variable} ${jetbrainsMono.variable}`}
    >
      <body className="min-h-screen bg-background text-foreground antialiased selection:bg-primary selection:text-primary-foreground">
        <QueryProvider>{children}</QueryProvider>
      </body>
    </html>
  );
}
