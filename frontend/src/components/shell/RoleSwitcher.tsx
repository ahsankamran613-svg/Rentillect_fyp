"use client";

/**
 * Rentillect — Dual-Role Workspace Switcher (Civic Navy & Multani Cobalt)
 *
 * Rendered in the Sidebar header for users who hold both `landlord` and
 * `tenant` roles, with Cobalt active accent for Landlord and Verified Jade
 * active accent for Tenant.
 */

import { useRouter } from "next/navigation";
import { ArrowLeftRight, Building2, KeyRound } from "lucide-react";
import { useAuthStore } from "@/stores/useAuthStore";
import type { ActiveView } from "@/types";

export function RoleSwitcher() {
  const router = useRouter();
  const roles = useAuthStore((s) => s.roles);
  const activeView = useAuthStore((s) => s.activeView);
  const setActiveView = useAuthStore((s) => s.setActiveView);

  const isDualRole = roles.includes("landlord") && roles.includes("tenant");

  if (!isDualRole) {
    return null;
  }

  const handleSwitch = (target: Extract<ActiveView, "landlord" | "tenant">) => {
    if (target === activeView) return;
    setActiveView(target);
    router.push(target === "landlord" ? "/landlord" : "/tenant");
  };

  return (
    <div
      className="rounded-lg bg-muted p-1"
      role="group"
      aria-label="Switch active workspace view"
    >
      <span className="sr-only">
        <ArrowLeftRight aria-hidden="true" />
        Workspace view
      </span>
      <div className="grid grid-cols-2 gap-1">
        <button
          type="button"
          onClick={() => handleSwitch("landlord")}
          aria-pressed={activeView === "landlord"}
          className={`flex items-center justify-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors ${
            activeView === "landlord"
              ? "bg-card text-foreground shadow-sm"
              : "text-muted-foreground hover:text-foreground"
          }`}
        >
          <Building2
            className={`h-3.5 w-3.5 ${
              activeView === "landlord" ? "text-primary" : "text-muted-foreground"
            }`}
            aria-hidden="true"
          />
          Landlord
        </button>
        <button
          type="button"
          onClick={() => handleSwitch("tenant")}
          aria-pressed={activeView === "tenant"}
          className={`flex items-center justify-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors ${
            activeView === "tenant"
              ? "bg-card text-foreground shadow-sm"
              : "text-muted-foreground hover:text-foreground"
          }`}
        >
          <KeyRound
            className={`h-3.5 w-3.5 ${
              activeView === "tenant" ? "text-[var(--jade)]" : "text-muted-foreground"
            }`}
            aria-hidden="true"
          />
          Tenant
        </button>
      </div>
    </div>
  );
}
