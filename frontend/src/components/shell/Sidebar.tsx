"use client";

/**
 * Rentillect — Role-Adaptive Sidebar Navigation (Phase 1 / Module 1)
 *
 * Displays Landlord, Tenant, or the dedicated 3-item Admin sidebar in the
 * Chinar Forest architectural rail, paired with the dual-role switcher and
 * user profile/sign-out controls.
 */

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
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
  { label: "Applications", href: "/landlord/applications", icon: UserCheck, soon: true },
  { label: "Leases & Vault", href: "/landlord/leases", icon: FileText, soon: true },
  { label: "Messages", href: "/landlord/chat", icon: MessageSquare, soon: true },
  { label: "Profile & Bank", href: "/profile", icon: UserCircle },
];

const TENANT_NAV: NavItem[] = [
  { label: "Overview", href: "/tenant", icon: Home },
  { label: "Browse Listings", href: "/properties", icon: Building2 },
  { label: "My Applications", href: "/tenant/applications", icon: UserCheck, soon: true },
  { label: "My Lease", href: "/tenant/lease", icon: FileText, soon: true },
  { label: "Messages", href: "/tenant/chat", icon: MessageSquare, soon: true },
  { label: "Profile & CNIC", href: "/profile", icon: UserCircle },
];

const ADMIN_NAV: NavItem[] = [
  { label: "Disputes", href: "/admin/disputes", icon: Scale },
  { label: "Users & Trust", href: "/admin/users", icon: Users, soon: true },
  { label: "Master Data", href: "/admin/master-data", icon: Database, soon: true },
];

interface SidebarProps {
  onNavigate?: () => void;
}

export function Sidebar({ onNavigate }: SidebarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const profile = useAuthStore((s) => s.profile);
  const roles = useAuthStore((s) => s.roles);
  const email = useAuthStore((s) => s.email);
  const activeView = useAuthStore((s) => s.activeView);
  const reset = useAuthStore((s) => s.reset);

  const isAdmin = roles.includes("admin");
  const navItems = isAdmin
    ? ADMIN_NAV
    : activeView === "landlord"
      ? LANDLORD_NAV
      : TENANT_NAV;

  const handleSignOut = async () => {
    try {
      const supabase = createClient();
      await supabase.auth.signOut();
    } finally {
      reset();
      router.push("/login");
      router.refresh();
    }
  };

  return (
    <aside className="flex h-full w-64 flex-col bg-[#0F3D2E] text-[#F2F6F3] border-r border-[#1e5240]">
      <div className="px-5 pt-6 pb-5 border-b border-[#1e5240] space-y-4">
        <Link
          href={isAdmin ? "/admin/disputes" : activeView === "landlord" ? "/landlord" : "/tenant"}
          onClick={onNavigate}
          className="flex items-center gap-2.5"
        >
          <span className="flex h-8 w-8 items-center justify-center rounded-md bg-white text-[#0F3D2E] font-heading text-sm font-bold">
            R
          </span>
          <div>
            <span className="block font-heading text-base font-semibold tracking-tight text-white">
              Rentillect
            </span>
            <span className="block text-[11px] text-[#9fc2b3]">
              {isAdmin ? "Mediation Console" : "Pakistan Rental Ledger"}
            </span>
          </div>
        </Link>

        {isAdmin ? (
          <div className="flex items-center gap-2 rounded-md border border-[#1e5240] bg-[#0a2d21] px-2.5 py-1.5 text-xs text-[#d6e7df]">
            <ShieldAlert className="h-3.5 w-3.5 text-[#7fb49e]" aria-hidden="true" />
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
                className="flex items-center justify-between rounded-md px-3 py-2 text-sm text-[#89ae9e]/75 cursor-not-allowed"
                title="Scheduled in upcoming milestone"
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{item.label}</span>
                </span>
                <span className="text-[10px] rounded px-1.5 py-0.5 bg-[#164434] text-[#9fc2b3]">
                  Next
                </span>
              </div>
            );
          }

          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              className={`flex items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                isActive
                  ? "bg-white text-[#0F3D2E]"
                  : "text-[#dbe9e2] hover:bg-[#194d3b] hover:text-white"
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-[#1e5240] p-4 space-y-3">
        <div className="min-w-0">
          <p className="truncate text-sm font-medium text-white">
            {profile?.full_name || "Loading account"}
          </p>
          <p className="truncate text-xs text-[#9fc2b3]">
            {email || roles.join(" / ")}
          </p>
        </div>

        <button
          type="button"
          onClick={handleSignOut}
          className="flex w-full items-center justify-center gap-2 rounded-md border border-[#245e49] bg-[#144736] px-3 py-2 text-xs font-medium text-[#e7f1ec] transition-colors hover:bg-[#1c5743]"
        >
          <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
          Sign out
        </button>
      </div>
    </aside>
  );
}
