"use client";

/**
 * Rentillect — Authenticated AppShell (Phase 1 / Module 1)
 *
 * Wraps all protected dashboard routes with the Chinar Forest sidebar rail,
 * responsive mobile navigation drawer, and clean Margalla Limestone canvas.
 */

import { useState, type ReactNode } from "react";
import { Menu, X } from "lucide-react";
import { Sidebar } from "./Sidebar";

interface AppShellProps {
  children: ReactNode;
}

export function AppShell({ children }: AppShellProps) {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen bg-[#F7F8F6] text-[#13201B] flex">
      {/* Desktop fixed left rail */}
      <div className="hidden lg:block lg:fixed lg:inset-y-0 lg:left-0 lg:w-64 lg:z-30">
        <Sidebar />
      </div>

      {/* Mobile slide-over drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#0d1f18]/50"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <div className="relative z-10 flex w-64 max-w-[80vw]">
            <Sidebar onNavigate={() => setMobileOpen(false)} />
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation menu"
              className="absolute right-2 top-2 rounded-md p-1.5 text-[#dbe9e2] hover:bg-[#194d3b]"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>
      )}

      {/* Main workspace column */}
      <div className="flex flex-1 flex-col lg:pl-64 min-w-0">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-[#D5DED8] bg-white px-4 py-3 lg:hidden">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation menu"
            className="inline-flex items-center gap-2 rounded-md border border-[#D5DED8] px-2.5 py-1.5 text-sm font-medium text-[#13201B] hover:bg-[#F7F8F6]"
          >
            <Menu className="h-4 w-4" />
            Menu
          </button>
          <span className="font-heading text-base font-semibold text-[#0F3D2E]">
            Rentillect
          </span>
        </header>

        <main className="flex-1 min-w-0 overflow-x-clip px-5 py-7 sm:px-8 lg:px-10 lg:py-9">
          <div className="mx-auto max-w-5xl min-w-0">{children}</div>
        </main>
      </div>
    </div>
  );
}
