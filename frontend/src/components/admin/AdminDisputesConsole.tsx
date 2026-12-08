"use client";

/**
 * Rentillect — Admin Disputes Mediation Console (Phase 7 / Screen 1 of 3)
 *
 * Split-docket tribunal workbench: lists escalated tenancy disputes on the left
 * and opens the selected Case Dossier on the right with signed Chronological
 * Evidence PDF inspection and mediation resolution controls.
 */

import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  FileText,
  Loader2,
  Scale,
} from "lucide-react";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import {
  fetchAdminDisputes,
  fetchAdminOverview,
  updateAdminDispute,
} from "@/lib/api";
import {
  canSubmitDisputeResolution,
  DISPUTE_CATEGORY_META,
  DISPUTE_STATUS_META,
  formatChatTimestamp,
} from "@/lib/phase7Meta";
import { createClient } from "@/lib/supabase/client";
import type {
  AdminOverviewStats,
  Dispute,
  DisputeStatus,
  LegalJurisdiction,
} from "@/types";

const STATUS_TABS: Array<{ key: string; label: string }> = [
  { key: "all", label: "All cases" },
  { key: "open", label: "Open queue" },
  { key: "under_mediation", label: "Under mediation" },
  { key: "resolved", label: "Resolved" },
  { key: "dismissed", label: "Dismissed" },
];

export function AdminDisputesConsole() {
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [disputes, setDisputes] = useState<Dispute[]>([]);
  const [overview, setOverview] = useState<AdminOverviewStats | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  // Resolution form state
  const [nextStatus, setNextStatus] = useState<
    "under_mediation" | "resolved" | "dismissed"
  >("under_mediation");
  const [resolutionNotes, setResolutionNotes] = useState("");
  const [saving, setSaving] = useState(false);

  const getToken = useCallback(async (): Promise<string | null> => {
    const supabase = createClient();
    const {
      data: { session },
    } = await supabase.auth.getSession();
    return session?.access_token ?? null;
  }, []);

  const loadData = useCallback(
    async (filterVal: string) => {
      setLoading(true);
      setError(null);
      try {
        const token = await getToken();
        if (!token) {
          setError("Your session has expired. Please sign in again.");
          return;
        }
        const [rows, stats] = await Promise.all([
          fetchAdminDisputes(token, filterVal),
          fetchAdminOverview(token),
        ]);
        setDisputes(rows);
        setOverview(stats);
        setSelectedId((prev) => {
          if (prev && rows.some((d) => d.id === prev)) return prev;
          return rows[0]?.id ?? null;
        });
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Could not load escalated disputes."
        );
      } finally {
        setLoading(false);
      }
    },
    [getToken]
  );

  useEffect(() => {
    loadData(statusFilter);
  }, [loadData, statusFilter]);

  const selected = disputes.find((d) => d.id === selectedId) ?? null;

  useEffect(() => {
    if (!selected) return;
    setNextStatus(
      selected.status === "open"
        ? "under_mediation"
        : (selected.status as "under_mediation" | "resolved" | "dismissed")
    );
    setResolutionNotes(selected.resolution_notes ?? "");
  }, [selected]);

  async function handleSaveDecision(e: React.FormEvent) {
    e.preventDefault();
    if (!selected) return;
    if (!canSubmitDisputeResolution(nextStatus, resolutionNotes)) {
      setError(
        "Enter resolution notes (at least 5 characters) when resolving or dismissing a dispute."
      );
      return;
    }

    setSaving(true);
    setError(null);
    setBanner(null);
    try {
      const token = await getToken();
      if (!token) {
        setError("Your session has expired. Please sign in again.");
        return;
      }
      const updated = await updateAdminDispute(token, selected.id, {
        status: nextStatus,
        resolution_notes: resolutionNotes.trim() || undefined,
      });
      setDisputes((prev) => {
        const nextList =
          statusFilter === "all" || updated.status === statusFilter
            ? prev.map((d) => (d.id === updated.id ? updated : d))
            : prev.filter((d) => d.id !== updated.id);
        if (!nextList.some((d) => d.id === selected.id)) {
          setSelectedId(nextList[0]?.id ?? null);
        }
        return nextList;
      });
      setBanner(
        `Case ${updated.id.slice(0, 8).toUpperCase()} updated to ${DISPUTE_STATUS_META[updated.status].label}.`
      );
      const stats = await fetchAdminOverview(token);
      setOverview(stats);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not update dispute status."
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1">
          <h1 className="font-heading text-2xl sm:text-[1.75rem] font-semibold text-foreground">
            Disputes mediation queue
          </h1>
          <p className="text-sm text-muted-foreground">
            Review escalated tenancy cases, inspect chronological evidence
            packets, and record formal mediation outcomes.
          </p>
        </div>

        {overview && (
          <div className="flex flex-wrap items-center gap-4 text-xs">
            <div className="rounded-md border border-border bg-card px-3.5 py-2">
              <span className="text-muted-foreground">Open queue: </span>
              <strong className="tabular-nums text-[var(--brass-ink)]">
                {overview.open_disputes_count}
              </strong>
            </div>
            <div className="rounded-md border border-border bg-card px-3.5 py-2">
              <span className="text-muted-foreground">Under mediation: </span>
              <strong className="tabular-nums text-primary">
                {overview.under_mediation_count}
              </strong>
            </div>
          </div>
        )}
      </header>

      {/* Filter Rail */}
      <div className="flex flex-wrap items-center gap-1.5 border-b border-border pb-3">
        {STATUS_TABS.map((tab) => {
          const active = statusFilter === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              onClick={() => setStatusFilter(tab.key)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                active
                  ? "bg-primary text-white"
                  : "bg-card border border-border text-muted-foreground hover:text-foreground"
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-md border border-transparent bg-[var(--destructive-soft)] px-4 py-3 text-xs text-[var(--destructive-ink)]">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {banner && (
        <div className="flex items-center justify-between gap-3 rounded-md border border-transparent bg-[var(--primary-soft)] px-4 py-2.5 text-xs text-primary">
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
        <div className="flex items-center justify-center rounded-lg border border-border bg-card py-16 text-xs text-muted-foreground gap-2">
          <Loader2 className="h-4 w-4 animate-spin text-primary" />
          Loading mediation docket...
        </div>
      ) : disputes.length === 0 ? (
        <section className="rounded-xl border border-border bg-card shadow-xs p-10 text-center space-y-2">
          <Scale className="mx-auto h-6 w-6 text-muted-foreground" aria-hidden="true" />
          <h2 className="font-heading text-base font-semibold text-foreground">
            No disputes in this queue
          </h2>
          <p className="text-xs text-muted-foreground max-w-md mx-auto">
            Escalated security deposit, rent receipt, maintenance liability, or
            unlawful eviction cases appear here with their compiled evidence
            packets.
          </p>
        </section>
      ) : (
        <div className="grid gap-5 lg:grid-cols-12 items-start">
          {/* Left 5 Columns: Case Docket List */}
          <aside className="lg:col-span-5 rounded-lg border border-border bg-card overflow-hidden">
            <div className="border-b border-[var(--divider)] bg-background px-4 py-2.5 flex items-center justify-between text-xs">
              <span className="font-semibold text-foreground">Case docket</span>
              <span className="tabular-nums text-muted-foreground">
                {disputes.length} case{disputes.length === 1 ? "" : "s"}
              </span>
            </div>

            <ul className="divide-y divide-[var(--divider)]">
              {disputes.map((d) => {
                const isSelected = d.id === selectedId;
                const sMeta = DISPUTE_STATUS_META[d.status as DisputeStatus];
                return (
                  <li key={d.id}>
                    <button
                      type="button"
                      onClick={() => setSelectedId(d.id)}
                      className={`w-full text-left px-4 py-3.5 transition-colors border-l-[3px] space-y-1.5 ${
                        isSelected
                          ? "border-l-[var(--brass)] bg-[var(--brass-soft)]/50"
                          : "border-l-transparent hover:bg-background"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-xs font-semibold tabular-nums text-foreground">
                          CASE-{d.id.slice(0, 8).toUpperCase()}
                        </span>
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${sMeta.badgeClass}`}
                        >
                          {sMeta.label}
                        </span>
                      </div>

                      <p className="text-sm font-medium text-foreground truncate">
                        {DISPUTE_CATEGORY_META[d.category]?.label || d.category}
                      </p>

                      <p className="text-xs text-muted-foreground truncate">
                        {d.raised_by_name || "Complainant"} vs.{" "}
                        {d.against_user_name || "Counterparty"}
                      </p>

                      <div className="flex items-center justify-between gap-2 text-[11px] text-muted-foreground">
                        <span className="truncate">
                          {d.property_title || "Tenancy record"}
                        </span>
                        <time className="shrink-0 tabular-nums">
                          {formatChatTimestamp(d.created_at).split(",")[0]}
                        </time>
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          </aside>

          {/* Right 7 Columns: Selected Case Dossier */}
          {selected && (
            <section className="lg:col-span-7 rounded-lg border border-border bg-card overflow-hidden">
              <div className="border-b border-[var(--divider)] px-6 py-4 flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-heading text-lg font-semibold text-foreground">
                      {DISPUTE_CATEGORY_META[selected.category]?.label ||
                        selected.category}
                    </h2>
                    {selected.jurisdiction && (
                      <JurisdictionSeal
                        jurisdiction={selected.jurisdiction as LegalJurisdiction}
                      />
                    )}
                  </div>
                  <p className="text-xs text-muted-foreground tabular-nums">
                    Reference CASE-{selected.id.slice(0, 8).toUpperCase()} ·
                    Filed {formatChatTimestamp(selected.created_at)}
                  </p>
                </div>

                <span
                  className={`rounded-full border px-2.5 py-1 text-xs font-medium ${
                    DISPUTE_STATUS_META[selected.status].badgeClass
                  }`}
                >
                  {DISPUTE_STATUS_META[selected.status].label}
                </span>
              </div>

              <div className="p-6 space-y-5">
                {/* Parties & Premises Table */}
                <dl className="grid gap-3 rounded-md border border-[var(--divider)] bg-background p-4 sm:grid-cols-2 text-xs">
                  <div>
                    <dt className="text-muted-foreground">Raised by</dt>
                    <dd className="mt-0.5 font-semibold text-foreground">
                      {selected.raised_by_name || selected.raised_by}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">Filed against</dt>
                    <dd className="mt-0.5 font-semibold text-foreground">
                      {selected.against_user_name || selected.against_user_id}
                    </dd>
                  </div>
                  <div className="sm:col-span-2">
                    <dt className="text-muted-foreground">Premises</dt>
                    <dd className="mt-0.5 font-medium text-foreground">
                      {selected.property_title || "Linked tenancy property"}
                    </dd>
                  </div>
                </dl>

                {/* Statement of Dispute */}
                <div className="space-y-1.5">
                  <h3 className="text-xs font-semibold text-foreground">
                    Statement of dispute
                  </h3>
                  <p className="text-sm text-foreground leading-relaxed whitespace-pre-wrap max-w-[70ch]">
                    {selected.description}
                  </p>
                </div>

                {/* Chronological Evidence Dossier Box */}
                <div className="rounded-md border border-transparent bg-[var(--primary-soft)] p-4 flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-start gap-2.5">
                    <FileText
                      className="h-4 w-4 text-primary mt-0.5 shrink-0"
                      aria-hidden="true"
                    />
                    <div className="text-xs">
                      <p className="font-semibold text-primary">
                        Attached chronological evidence dossier
                      </p>
                      <p className="text-muted-foreground mt-0.5">
                        {selected.evidence_pdf_url
                          ? "Compiled snapshot of lease summary, compliance checklist, rent ledger, repairs, and chat history."
                          : "No evidence PDF snapshot was attached to this case."}
                      </p>
                    </div>
                  </div>

                  {selected.evidence_pdf_url && (
                    <a
                      href={selected.evidence_pdf_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-md bg-primary px-3.5 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
                    >
                      Inspect evidence PDF
                      <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  )}
                </div>

                {/* Mediation Decision Form */}
                <form
                  onSubmit={handleSaveDecision}
                  className="border-t border-[var(--divider)] pt-5 space-y-4"
                >
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <label
                        htmlFor="mediation-status"
                        className="block text-xs font-semibold text-foreground"
                      >
                        Mediation status
                      </label>
                      <select
                        id="mediation-status"
                        value={nextStatus}
                        onChange={(e) =>
                          setNextStatus(
                            e.target.value as
                              | "under_mediation"
                              | "resolved"
                              | "dismissed"
                          )
                        }
                        className="w-full rounded-md border border-input bg-card px-3 py-2 text-xs text-foreground focus:border-primary focus:outline-none"
                      >
                        <option value="under_mediation">Under mediation</option>
                        <option value="resolved">Resolved</option>
                        <option value="dismissed">Dismissed</option>
                      </select>
                    </div>

                    {selected.resolved_at && (
                      <div className="space-y-1 text-xs">
                        <span className="block font-semibold text-foreground">
                          Last closed on
                        </span>
                        <span className="block pt-1.5 tabular-nums text-muted-foreground">
                          {formatChatTimestamp(selected.resolved_at)}
                        </span>
                      </div>
                    )}
                  </div>

                  <div className="space-y-1.5">
                    <label
                      htmlFor="resolution-notes"
                      className="block text-xs font-semibold text-foreground"
                    >
                      Mediator resolution notes
                    </label>
                    <textarea
                      id="resolution-notes"
                      rows={4}
                      value={resolutionNotes}
                      onChange={(e) => setResolutionNotes(e.target.value)}
                      placeholder="Record factual findings from the evidence PDF and the agreed settlement or directive..."
                      className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground leading-relaxed focus:border-primary focus:outline-none"
                    />
                  </div>

                  <div className="flex items-center justify-end gap-3">
                    <button
                      type="submit"
                      disabled={saving}
                      className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow disabled:opacity-60"
                    >
                      {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                      Save mediation decision
                    </button>
                  </div>
                </form>
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
