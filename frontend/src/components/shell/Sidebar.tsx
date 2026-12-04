"use client";

/**
 * Rentillect — Role-Adaptive Sidebar Navigation (Civic Navy & Multani Cobalt)
 *
 * Displays Landlord, Tenant, or the dedicated 3-item Admin sidebar in the
 * Deep Civic Navy architectural rail, with role-coded active navigation
 * accents (Cobalt for Landlord, Verified Jade for Tenant, Burnished Brass for Admin).
 */

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import {
  Building2,
  FileText,
  Home,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  Scale,
  ShieldAlert,
  UserCheck,
  UserCircle,
  Users,
  Database,
  type LucideIcon,
} from "lucide-react";
import { createClient } from "@/lib/supabase/client";
import { useAuthStore } from "@/stores/useAuthStore";
import { RoleSwitcher } from "./RoleSwitcher";

interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  soon?: boolean;
}

const LANDLORD_NAV: NavItem[] = [
  { label: "Overview", href: "/landlord", icon: LayoutDashboard },
  { label: "Properties", href: "/landlord/properties", icon: Building2 },
  { label: "Applications", href: "/landlord/applications", icon: UserCheck },
  { label: "Agreements & Docs", href: "/landlord/leases", icon: FileText },
  { label: "Messages", href: "/landlord/chat", icon: MessageSquare },
  { label: "Profile & Bank", href: "/profile", icon: UserCircle },
];

const TENANT_NAV: NavItem[] = [
  { label: "Overview", href: "/tenant", icon: Home },
  { label: "Browse Listings", href: "/properties", icon: Building2 },
  { label: "My Applications", href: "/tenant/applications", icon: UserCheck },
  { label: "My Lease", href: "/tenant/lease", icon: FileText },
  { label: "Messages", href: "/tenant/chat", icon: MessageSquare },
  { label: "Profile & Identity", href: "/profile", icon: UserCircle },
];

const ADMIN_NAV: NavItem[] = [
  { label: "Disputes", href: "/admin/disputes", icon: Scale },
  { label: "Moderation", href: "/admin/moderation", icon: Users },
  { label: "Master catalog", href: "/admin/catalog", icon: Database },
];

interface SidebarProps {
  onNavigate?: () => void;
}

export function Sidebar({ onNavigate }: SidebarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();
  const profile = useAuthStore((s) => s.profile);
  const roles = useAuthStore((s) => s.roles);
  const email = useAuthStore((s) => s.email);
  const activeView = useAuthStore((s) => s.activeView);
  const summary = useAuthStore((s) => s.summary);
  const reset = useAuthStore((s) => s.reset);

  const getBadgeCount = (href: string): number | null => {
    if (href === "/landlord/properties") return summary.properties_count || null;
    if (href === "/landlord/leases" || href === "/tenant/lease") {
      return summary.active_leases_count || null;
    }
    if (href === "/tenant/applications") return summary.applications_count || null;
    if (href === "/landlord/chat" || href === "/tenant/chat") {
      return summary.open_disputes_count || null;
    }
    return null;
  };

  const isAdmin = roles.includes("admin");
  const isLandlordView = !isAdmin && activeView === "landlord";
  const navItems = isAdmin
    ? ADMIN_NAV
    : isLandlordView
      ? LANDLORD_NAV
      : TENANT_NAV;

  // Role-coded accent classes for brand emblem and active navigation items
  const roleAccent = isAdmin
    ? {
        icon: "text-[var(--brass)]",
        dot: "bg-[var(--brass)]",
        brandDot: "bg-[#F59E0B]",
      }
    : isLandlordView
      ? {
          icon: "text-primary",
          dot: "bg-primary",
          brandDot: "bg-[#60A5FA]",
        }
      : {
          icon: "text-[var(--jade)]",
          dot: "bg-[var(--jade)]",
          brandDot: "bg-[#2DD4BF]",
        };

  const handleSignOut = async () => {
    try {
      const supabase = createClient();
      await supabase.auth.signOut();
    } finally {
      queryClient.clear();
      reset();
      router.push("/login");
      router.refresh();
    }
  };

  return (
    <aside className="flex h-full w-64 flex-col bg-[var(--sidebar)] text-[var(--sidebar-foreground)] border-r border-[var(--sidebar-border)]">
      <div className="px-5 pt-6 pb-5 border-b border-[var(--sidebar-border)] space-y-4">
        <Link
          href={isAdmin ? "/admin/disputes" : isLandlordView ? "/landlord" : "/tenant"}
          onClick={onNavigate}
          className="flex items-center gap-2.5"
        >
          <span className="relative flex h-8 w-8 items-center justify-center rounded-lg bg-white text-[var(--navy)] font-heading text-sm font-bold shadow-xs">
            R
            <span
              className={`absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full ring-2 ring-[var(--sidebar)] ${roleAccent.brandDot}`}
              aria-hidden="true"
            />
          </span>
          <div>
            <span className="block font-heading text-base font-semibold tracking-tight text-white">
              Rentillect
            </span>
            <span className="block text-[11px] text-[#94A8C9]">
              {isAdmin ? "Mediation Console" : "Rental Management"}
            </span>
          </div>
        </Link>

        {isAdmin ? (
          <div className="flex items-center gap-2 rounded-lg border border-[#B4690E]/45 bg-[#B4690E]/15 px-2.5 py-1.5 text-xs font-medium text-[#FDE68A]">
            <ShieldAlert className="h-3.5 w-3.5 text-[#FBBF24]" aria-hidden="true" />
            <span>Administrator access</span>
          </div>
        ) : (
          <RoleSwitcher />
        )}
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1" aria-label="Main navigation">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive =
            pathname === item.href ||
            (item.href !== "/landlord" &&
              item.href !== "/tenant" &&
              pathname.startsWith(`${item.href}/`));

          if (item.soon) {
            return (
              <div
                key={item.href}
                className="flex items-center justify-between rounded-lg px-3 py-2 text-sm text-[#94A8C9]/70 cursor-not-allowed"
                title="Scheduled in upcoming milestone"
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{item.label}</span>
                </span>
                <span className="text-[10px] rounded px-1.5 py-0.5 bg-[var(--navy-muted)] text-[#94A8C9]">
                  Next
                </span>
              </div>
            );
          }

          const badgeCount = getBadgeCount(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              className={`flex items-center justify-between gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                isActive
                  ? "bg-white text-[var(--navy)] shadow-xs"
                  : "text-[#CBD5E1] hover:bg-[var(--navy-muted)] hover:text-white"
              }`}
            >
              <span className="flex items-center gap-2.5 min-w-0">
                <Icon
                  className={`h-4 w-4 shrink-0 ${isActive ? roleAccent.icon : "text-[#94A8C9]"}`}
                  aria-hidden="true"
                />
                <span className="truncate">{item.label}</span>
              </span>
              <span className="flex items-center gap-1.5 shrink-0">
                {badgeCount !== null && (
                  <span
                    className={`rounded-full px-1.5 py-0.25 font-mono text-[10px] font-semibold tabular-nums ${
                      isActive
                        ? "bg-[var(--navy)]/10 text-[var(--navy)]"
                        : "bg-white/10 text-[#CBD5E1]"
                    }`}
                  >
                    {badgeCount}
                  </span>
                )}
                {isActive && (
                  <span
                    className={`h-1.5 w-1.5 shrink-0 rounded-full ${roleAccent.dot}`}
                    aria-hidden="true"
                  />
                )}
              </span>
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-[var(--sidebar-border)] p-4 space-y-3">
        <div className="min-w-0">
          <p className="truncate text-sm font-medium text-white">
            {profile?.full_name || "Loading account"}
          </p>
          <p className="truncate text-xs text-[#94A8C9]">
            {email || roles.join(" / ")}
          </p>
        </div>

        <button
          type="button"
          onClick={handleSignOut}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-[var(--sidebar-border)] bg-[var(--navy-muted)] px-3 py-2 text-xs font-medium text-[#E2E8F0] transition-colors hover:bg-[#243B64] hover:text-white"
        >
          <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
          Sign out
        </button>
      </div>
    </aside>
  );
}
