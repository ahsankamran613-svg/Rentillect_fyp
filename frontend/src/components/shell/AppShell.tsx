"use client";

/**
 * Rentillect — Authenticated AppShell (Civic Navy & Multani Cobalt)
 *
 * Wraps all protected dashboard routes with the Deep Civic Navy sidebar rail,
 * responsive mobile navigation drawer, and Warm Travertine canvas.
 */

import { useState, type ReactNode } from "react";
import { Menu, X } from "lucide-react";
import { DemoReviewerBar } from "./DemoReviewerBar";
import { RentillectLogo } from "./RentillectLogo";
import { Sidebar } from "./Sidebar";

interface AppShellProps {
  children: ReactNode;
}

export function AppShell({ children }: AppShellProps) {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen bg-background text-foreground flex">
      {/* Desktop fixed left rail */}
      <div className="hidden lg:block lg:fixed lg:inset-y-0 lg:left-0 lg:w-64 lg:z-30">
        <Sidebar />
      </div>

      {/* Mobile slide-over drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#0B1324]/40 backdrop-blur-[2px]"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <div className="relative z-10 flex w-64 max-w-[80vw]">
            <Sidebar onNavigate={() => setMobileOpen(false)} />
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation menu"
              className="absolute right-2 top-2 rounded-md p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>
      )}

      {/* Main workspace column */}
      <div className="flex flex-1 flex-col lg:pl-64 min-w-0">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-border bg-card/90 px-4 py-2.5 backdrop-blur lg:hidden">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation menu"
            className="inline-flex items-center gap-2 rounded-md border border-border bg-card px-2.5 py-1.5 text-sm font-medium text-foreground hover:bg-muted"
          >
            <Menu className="h-4 w-4" />
            Menu
          </button>
          <span className="inline-flex items-center gap-2 font-heading text-base font-semibold text-[var(--navy)]">
            <RentillectLogo variant="navy" size="sm" />
            Rentillect
          </span>
        </header>

        <DemoReviewerBar />

        <main className="flex-1 min-w-0 overflow-x-clip px-5 py-8 sm:px-8 lg:px-12 lg:py-10">
          <div className="mx-auto max-w-5xl min-w-0">{children}</div>
        </main>
      </div>
    </div>
  );
}
