"use client";

/**
 * Rentillect — Admin Trust & Moderation Console (Phase 7 / Screen 2 of 3)
 *
 * Segmented governance register for:
 *   1. Platform accounts (suspend fraudulent accounts with mandatory reason / reinstate)
 *   2. Property listings (delist fraudulent or reported listings)
 */

import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  Ban,
  Building2,
  CheckCircle2,
  Loader2,
  RotateCcw,
  Search,
  Users,
} from "lucide-react";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import {
  delistAdminProperty,
  fetchAdminProperties,
  fetchAdminUsers,
  formatPKR,
  updateAdminUserStatus,
} from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import { useAuthStore } from "@/stores/useAuthStore";
import type { AdminProperty, AdminUser, LegalJurisdiction } from "@/types";

type ModerationTab = "users" | "properties";

export function AdminModerationConsole() {
  const currentAdminId = useAuthStore((s) => s.profile?.id ?? "");
  const [tab, setTab] = useState<ModerationTab>("users");

  const [users, setUsers] = useState<AdminUser[]>([]);
  const [properties, setProperties] = useState<AdminProperty[]>([]);
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  // Inline suspend drawer state
  const [suspendingUserId, setSuspendingUserId] = useState<string | null>(null);
  const [suspendReason, setSuspendReason] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search), 300);
    return () => clearTimeout(timer);
  }, [search]);

  const getToken = useCallback(async (): Promise<string | null> => {
    const supabase = createClient();
    const {
      data: { session },
    } = await supabase.auth.getSession();
    return session?.access_token ?? null;
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    async function loadRegister() {
      setLoading(true);
      setError(null);
      try {
        const token = await getToken();
        if (!active || controller.signal.aborted) return;
        if (!token) {
          setError("Your session has expired. Please sign in again.");
          return;
        }
        if (tab === "users") {
          const rows = await fetchAdminUsers(token, {
            search: debouncedSearch.trim() || undefined,
            account_status: statusFilter,
            signal: controller.signal,
          });
          if (active && !controller.signal.aborted) setUsers(rows);
        } else {
          const rows = await fetchAdminProperties(token, {
            search: debouncedSearch.trim() || undefined,
            status: statusFilter,
            signal: controller.signal,
          });
          if (active && !controller.signal.aborted) setProperties(rows);
        }
      } catch (err) {
        if (err instanceof Error && err.name === "AbortError") return;
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Could not load moderation register."
          );
        }
      } finally {
        if (active && !controller.signal.aborted) setLoading(false);
      }
    }

    void loadRegister();
    return () => {
      active = false;
      controller.abort();
    };
  }, [debouncedSearch, getToken, statusFilter, tab]);

  async function handleSuspendConfirm(user: AdminUser) {
    if (suspendReason.trim().length < 5) {
      setError(
        "Enter a clear suspension reason (at least 5 characters) before suspending."
      );
      return;
    }
    setBusyId(user.id);
    setError(null);
    setBanner(null);
    try {
      const token = await getToken();
      if (!token) {
        setError("Your session has expired. Please sign in again.");
        return;
      }
      const updated = await updateAdminUserStatus(token, user.id, {
        account_status: "suspended",
        suspension_reason: suspendReason.trim(),
      });
      setUsers((prev) =>
        statusFilter === "all" || updated.account_status === statusFilter
          ? prev.map((u) => (u.id === updated.id ? updated : u))
          : prev.filter((u) => u.id !== updated.id)
      );
      setSuspendingUserId(null);
      setSuspendReason("");
      setBanner(`Account suspended for ${updated.full_name}.`);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not suspend account."
      );
    } finally {
      setBusyId(null);
    }
  }

  async function handleReinstate(user: AdminUser) {
    setBusyId(user.id);
    setError(null);
    setBanner(null);
    try {
      const token = await getToken();
      if (!token) {
        setError("Your session has expired. Please sign in again.");
        return;
      }
      const updated = await updateAdminUserStatus(token, user.id, {
        account_status: "active",
      });
      setUsers((prev) =>
        statusFilter === "all" || updated.account_status === statusFilter
          ? prev.map((u) => (u.id === updated.id ? updated : u))
          : prev.filter((u) => u.id !== updated.id)
      );
      setBanner(`Account reinstated for ${updated.full_name}.`);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not reinstate account."
      );
    } finally {
      setBusyId(null);
    }
  }

  async function handleDelist(prop: AdminProperty) {
    setBusyId(prop.id);
    setError(null);
    setBanner(null);
    try {
      const token = await getToken();
      if (!token) {
        setError("Your session has expired. Please sign in again.");
        return;
      }
      const updated = await delistAdminProperty(
        token,
        prop.id,
        "Delisted by platform administrator"
      );
      setProperties((prev) =>
        statusFilter === "all" || updated.status === statusFilter
          ? prev.map((p) => (p.id === updated.id ? updated : p))
          : prev.filter((p) => p.id !== updated.id)
      );
      setBanner(`Listing "${updated.title}" has been delisted.`);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not delist property."
      );
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-5">
        <div className="space-y-1">
          <h1 className="font-heading text-2xl font-semibold text-foreground">
            Trust and moderation
          </h1>
          <p className="text-sm text-muted-foreground">
            Suspend or reinstate fraudulent accounts and delist misrepresented
            property listings.
          </p>
        </div>

        <div className="flex items-center rounded-md border border-border bg-white p-1">
          <button
            type="button"
            onClick={() => {
              setTab("users");
              setStatusFilter("all");
              setSearch("");
            }}
            className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-xs font-medium ${
              tab === "users"
                ? "bg-primary text-white"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            <Users className="h-3.5 w-3.5" aria-hidden="true" />
            Accounts
          </button>
          <button
            type="button"
            onClick={() => {
              setTab("properties");
              setStatusFilter("all");
              setSearch("");
            }}
            className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-xs font-medium ${
              tab === "properties"
                ? "bg-primary text-white"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            <Building2 className="h-3.5 w-3.5" aria-hidden="true" />
            Property listings
          </button>
        </div>
      </header>

      {/* Search & Status Filter Strip */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-muted-foreground" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={
              tab === "users"
                ? "Filter by full name, CNIC, or mobile number..."
                : "Filter by listing title, owner, sector, or city..."
            }
            className="w-full rounded-md border border-input bg-white pl-9 pr-3 py-2 text-xs text-foreground focus:border-primary focus:outline-none"
          />
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by status"
          className="rounded-md border border-input bg-white px-3 py-2 text-xs text-foreground focus:border-primary focus:outline-none"
        >
          <option value="all">All statuses</option>
          {tab === "users" ? (
            <>
              <option value="active">Active</option>
              <option value="suspended">Suspended</option>
            </>
          ) : (
            <>
              <option value="active">Active</option>
              <option value="occupied">Occupied</option>
              <option value="draft">Draft</option>
              <option value="delisted">Delisted</option>
            </>
          )}
        </select>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-md border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-4 py-3 text-xs text-[var(--destructive-ink)]">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {banner && (
        <div className="flex items-center justify-between gap-3 rounded-md border border-primary/25 bg-[var(--primary-soft)] px-4 py-2.5 text-xs text-primary">
          <span className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            {banner}
          </span>
          <button
            type="button"
            onClick={() => setBanner(null)}
            className="hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center rounded-lg border border-border bg-white py-14 text-xs text-muted-foreground gap-2">
          <Loader2 className="h-4 w-4 animate-spin text-primary" />
          Loading register...
        </div>
      ) : tab === "users" ? (
        <section className="rounded-lg border border-border bg-white overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[var(--divider)] bg-background text-muted-foreground">
                <tr>
                  <th className="px-4 py-3 font-semibold">Account holder</th>
                  <th className="px-4 py-3 font-semibold">CNIC &amp; mobile</th>
                  <th className="px-4 py-3 font-semibold">Roles</th>
                  <th className="px-4 py-3 font-semibold">Activity</th>
                  <th className="px-4 py-3 font-semibold">Status</th>
                  <th className="px-4 py-3 font-semibold text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--divider)]">
                {users.length === 0 ? (
                  <tr>
                    <td
                      colSpan={6}
                      className="px-4 py-10 text-center text-muted-foreground"
                    >
                      No accounts matched your filter.
                    </td>
                  </tr>
                ) : (
                  users.map((u) => {
                    const isSelf = u.id === currentAdminId;
                    const isSuspended = u.account_status === "suspended";
                    const isPrompting = suspendingUserId === u.id;

                    return (
                      <tr key={u.id} className="align-top">
                        <td className="px-4 py-3.5">
                          <p className="font-semibold text-foreground">
                            {u.full_name}
                          </p>
                          {u.suspension_reason && (
                            <p className="mt-1 text-[11px] text-[var(--destructive-ink)] max-w-xs">
                              Reason: {u.suspension_reason}
                            </p>
                          )}
                        </td>
                        <td className="px-4 py-3.5 tabular-nums text-muted-foreground">
                          <p>{u.cnic || "CNIC not filed"}</p>
                          <p className="text-[11px]">{u.phone || "—"}</p>
                        </td>
                        <td className="px-4 py-3.5">
                          <div className="flex flex-wrap gap-1">
                            {u.roles.map((r) => (
                              <span
                                key={r}
                                className="rounded border border-border bg-background px-2 py-0.5 text-[11px] capitalize text-foreground"
                              >
                                {r}
                              </span>
                            ))}
                          </div>
                        </td>
                        <td className="px-4 py-3.5 tabular-nums text-muted-foreground">
                          {u.properties_count} properties ·{" "}
                          {u.active_leases_count} leases · {u.disputes_count}{" "}
                          disputes
                        </td>
                        <td className="px-4 py-3.5">
                          <span
                            className={`rounded border px-2 py-0.5 text-[11px] font-medium ${
                              isSuspended
                                ? "border-[var(--destructive)]/35 bg-[var(--destructive-soft)] text-[var(--destructive-ink)]"
                                : "border-primary/30 bg-[var(--primary-soft)] text-primary"
                            }`}
                          >
                            {isSuspended ? "Suspended" : "Active"}
                          </span>
                        </td>
                        <td className="px-4 py-3.5 text-right">
                          {isSelf ? (
                            <span className="text-[11px] text-muted-foreground">
                              Current session
                            </span>
                          ) : isSuspended ? (
                            <button
                              type="button"
                              disabled={busyId === u.id}
                              onClick={() => handleReinstate(u)}
                              className="inline-flex items-center gap-1.5 rounded-md border border-primary/35 bg-white px-2.5 py-1.5 text-[11px] font-medium text-primary hover:bg-[var(--primary-soft)] disabled:opacity-60"
                            >
                              <RotateCcw className="h-3 w-3" />
                              Reinstate
                            </button>
                          ) : isPrompting ? (
                            <div className="flex flex-col items-end gap-1.5 min-w-[220px]">
                              <input
                                type="text"
                                value={suspendReason}
                                onChange={(e) =>
                                  setSuspendReason(e.target.value)
                                }
                                placeholder="Reason for suspension..."
                                className="w-full rounded border border-input px-2.5 py-1.5 text-xs text-foreground focus:border-[var(--destructive)] focus:outline-none"
                              />
                              <div className="flex gap-1.5">
                                <button
                                  type="button"
                                  onClick={() => {
                                    setSuspendingUserId(null);
                                    setSuspendReason("");
                                  }}
                                  className="rounded border border-input px-2 py-1 text-[11px] text-muted-foreground"
                                >
                                  Cancel
                                </button>
                                <button
                                  type="button"
                                  disabled={busyId === u.id}
                                  onClick={() => handleSuspendConfirm(u)}
                                  className="rounded bg-[var(--destructive)] px-2.5 py-1 text-[11px] font-medium text-white hover:bg-[var(--destructive)] disabled:opacity-60"
                                >
                                  Confirm suspend
                                </button>
                              </div>
                            </div>
                          ) : (
                            <button
                              type="button"
                              onClick={() => {
                                setSuspendingUserId(u.id);
                                setSuspendReason("");
                              }}
                              className="inline-flex items-center gap-1.5 rounded-md border border-[var(--destructive)]/35 bg-white px-2.5 py-1.5 text-[11px] font-medium text-[var(--destructive-ink)] hover:bg-[var(--destructive-soft)]"
                            >
                              <Ban className="h-3 w-3" />
                              Suspend
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </section>
      ) : (
        <section className="rounded-lg border border-border bg-white overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[var(--divider)] bg-background text-muted-foreground">
                <tr>
                  <th className="px-4 py-3 font-semibold">Listing</th>
                  <th className="px-4 py-3 font-semibold">Owner</th>
                  <th className="px-4 py-3 font-semibold">Jurisdiction</th>
                  <th className="px-4 py-3 font-semibold">Monthly rent</th>
                  <th className="px-4 py-3 font-semibold">Status</th>
                  <th className="px-4 py-3 font-semibold text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--divider)]">
                {properties.length === 0 ? (
                  <tr>
                    <td
                      colSpan={6}
                      className="px-4 py-10 text-center text-muted-foreground"
                    >
                      No property listings matched your filter.
                    </td>
                  </tr>
                ) : (
                  properties.map((p) => {
                    const isDelisted = p.status === "delisted";
                    return (
                      <tr key={p.id}>
                        <td className="px-4 py-3.5">
                          <p className="font-semibold text-foreground">
                            {p.title}
                          </p>
                          <p className="text-[11px] text-muted-foreground">
                            {[p.area_name, p.city_name]
                              .filter(Boolean)
                              .join(", ")}
                          </p>
                        </td>
                        <td className="px-4 py-3.5 text-muted-foreground">
                          {p.owner_name || "Landlord"}
                        </td>
                        <td className="px-4 py-3.5">
                          <JurisdictionSeal
                            jurisdiction={p.jurisdiction as LegalJurisdiction}
                          />
                        </td>
                        <td className="px-4 py-3.5 font-medium tabular-nums text-foreground">
                          {formatPKR(p.rent_amount)}
                        </td>
                        <td className="px-4 py-3.5">
                          <span
                            className={`rounded border px-2 py-0.5 text-[11px] capitalize font-medium ${
                              isDelisted
                                ? "border-[var(--destructive)]/35 bg-[var(--destructive-soft)] text-[var(--destructive-ink)]"
                                : p.status === "active"
                                  ? "border-primary/30 bg-[var(--primary-soft)] text-primary"
                                  : "border-input bg-background text-muted-foreground"
                            }`}
                          >
                            {p.status}
                          </span>
                        </td>
                        <td className="px-4 py-3.5 text-right">
                          {isDelisted ? (
                            <span className="text-[11px] text-muted-foreground">
                              Delisted
                            </span>
                          ) : (
                            <button
                              type="button"
                              disabled={busyId === p.id}
                              onClick={() => handleDelist(p)}
                              className="inline-flex items-center gap-1.5 rounded-md border border-[var(--destructive)]/35 bg-white px-2.5 py-1.5 text-[11px] font-medium text-[var(--destructive-ink)] hover:bg-[var(--destructive-soft)] disabled:opacity-60"
                            >
                              {busyId === p.id ? (
                                <Loader2 className="h-3 w-3 animate-spin" />
                              ) : (
                                <Ban className="h-3 w-3" />
                              )}
                              Delist listing
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
