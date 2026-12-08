"use client";

/**
 * Rentillect — Role-Adaptive Sidebar Navigation (Civic Navy & Multani Cobalt)
 *
 * Displays Landlord, Tenant, or the dedicated 3-item Admin sidebar in the
 * clean light sidebar rail, with role-coded active navigation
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
import { RentillectLogo } from "./RentillectLogo";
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
        active: "bg-[var(--brass-soft)] text-[var(--brass-ink)]",
      }
    : isLandlordView
      ? {
          icon: "text-primary",
          dot: "bg-primary",
          active: "bg-[var(--primary-soft)] text-[var(--navy)]",
        }
      : {
          icon: "text-[var(--jade)]",
          dot: "bg-[var(--jade)]",
          active: "bg-[var(--jade-soft)] text-[var(--jade-ink)]",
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

  const initials = (profile?.full_name || email || "R")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");

  return (
    <aside className="flex h-full w-64 flex-col bg-[var(--sidebar)] text-[var(--sidebar-foreground)] border-r border-[var(--sidebar-border)]">
      <div className="px-4 pt-5 pb-4 space-y-4">
        <Link
          href={isAdmin ? "/admin/disputes" : isLandlordView ? "/landlord" : "/tenant"}
          onClick={onNavigate}
          className="flex items-center gap-2.5 px-1"
        >
          <RentillectLogo
            variant="navy"
            size="md"
            dotClassName={roleAccent.dot}
            dotRingClassName="ring-[var(--sidebar)]"
          />
          <div className="leading-tight">
            <span className="block font-heading text-[15px] font-semibold tracking-tight text-foreground">
              Rentillect
            </span>
            <span className="block text-[11px] text-muted-foreground">
              {isAdmin ? "Mediation Console" : "Rental Management"}
            </span>
          </div>
        </Link>

        {isAdmin ? (
          <div className="flex items-center gap-2 rounded-lg bg-[var(--brass-soft)] px-2.5 py-1.5 text-xs font-medium text-[var(--brass-ink)]">
            <ShieldAlert className="h-3.5 w-3.5 text-[var(--brass)]" aria-hidden="true" />
            <span>Administrator access</span>
          </div>
        ) : (
          <RoleSwitcher />
        )}
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-2 space-y-0.5" aria-label="Main navigation">
        <p className="px-3 pb-1.5 text-[11px] font-medium uppercase tracking-wider text-muted-foreground/80">
          Menu
        </p>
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
                className="flex items-center justify-between rounded-lg px-3 py-2 text-sm text-muted-foreground/60 cursor-not-allowed"
                title="Scheduled in upcoming milestone"
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{item.label}</span>
                </span>
                <span className="text-[11px] rounded px-1.5 py-0.5 bg-muted text-muted-foreground">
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
              aria-current={isActive ? "page" : undefined}
              className={`relative flex items-center justify-between gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                isActive
                  ? roleAccent.active
                  : "text-muted-foreground hover:bg-muted/60 hover:text-foreground"
              }`}
            >
              {isActive && (
                <span
                  className={`absolute left-0 top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full ${roleAccent.dot}`}
                  aria-hidden="true"
                />
              )}
              <span className="flex items-center gap-2.5 min-w-0">
                <Icon
                  className={`h-4 w-4 shrink-0 ${isActive ? roleAccent.icon : "text-muted-foreground"}`}
                  aria-hidden="true"
                />
                <span className="truncate">{item.label}</span>
              </span>
              {badgeCount !== null && (
                <span className="shrink-0 rounded-full bg-card px-1.5 py-px text-[11px] font-medium tabular-nums text-muted-foreground ring-1 ring-border">
                  {badgeCount}
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-[var(--sidebar-border)] p-3">
        <div className="flex items-center gap-3 rounded-lg px-2 py-1.5">
          <span
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-gradient text-xs font-semibold text-white"
            aria-hidden="true"
          >
            {initials}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-foreground">
              {profile?.full_name || "Loading account"}
            </p>
            <p className="truncate text-xs text-muted-foreground">
              {email || roles.join(" / ")}
            </p>
          </div>
          <button
            type="button"
            onClick={handleSignOut}
            title="Sign out"
            aria-label="Sign out"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </div>
    </aside>
  );
}
