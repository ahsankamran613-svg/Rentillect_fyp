/**
 * Rentillect — Auth & Active Role Store (Phase 1 / Module 1)
 *
 * Zustand store keeping the authenticated user's profile, granted roles,
 * dashboard summary counts, and active workspace view (`landlord` | `tenant` | `admin`)
 * synchronized across the AppShell and dashboard pages.
 */

import { create } from "zustand";
import type {
  ActiveView,
  DashboardSummary,
  Profile,
  ProfileMeResponse,
  UserRole,
} from "@/types";

interface AuthState {
  profile: Profile | null;
  roles: UserRole[];
  email: string | null;
  summary: DashboardSummary;
  activeView: ActiveView;
  hydrated: boolean;
  suspendedReason: string | null;
  hydrateFromMe: (data: ProfileMeResponse, preferredView?: ActiveView) => void;
  setActiveView: (view: ActiveView) => void;
  setProfile: (profile: Profile) => void;
  setRoles: (roles: UserRole[]) => void;
  setSuspended: (reason: string) => void;
  reset: () => void;
}

const EMPTY_SUMMARY: DashboardSummary = {
  properties_count: 0,
  applications_count: 0,
  active_leases_count: 0,
  open_disputes_count: 0,
};

function resolveInitialView(
  roles: UserRole[],
  preferred?: ActiveView
): ActiveView {
  if (preferred && roles.includes(preferred)) return preferred;
  if (roles.includes("admin")) return "admin";
  if (roles.includes("landlord")) return "landlord";
  return "tenant";
}

export const useAuthStore = create<AuthState>((set) => ({
  profile: null,
  roles: [],
  email: null,
  summary: EMPTY_SUMMARY,
  activeView: "tenant",
  hydrated: false,
  suspendedReason: null,

  hydrateFromMe: (data, preferredView) =>
    set((state) => ({
      profile: data.profile,
      roles: data.roles,
      email: data.email,
      summary: data.summary,
      activeView: resolveInitialView(
        data.roles,
        preferredView ?? (state.hydrated ? state.activeView : undefined)
      ),
      hydrated: true,
      suspendedReason: null,
    })),

  setActiveView: (view) => set({ activeView: view }),

  setProfile: (profile) => set({ profile }),

  setRoles: (roles) => set({ roles }),

  setSuspended: (reason) =>
    set({
      suspendedReason: reason,
      hydrated: true,
    }),

  reset: () =>
    set({
      profile: null,
      roles: [],
      email: null,
      summary: EMPTY_SUMMARY,
      activeView: "tenant",
      hydrated: false,
      suspendedReason: null,
    }),
}));
