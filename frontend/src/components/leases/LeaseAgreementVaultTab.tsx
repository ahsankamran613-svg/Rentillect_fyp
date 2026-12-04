"use client";

/**
 * Rentillect — Agreement Folio & Private Vault Tab (Phase 4 / Module 5)
 *
 * Asymmetric 7/5 layout pairing the Executed Lease Folio (draft PDF download,
 * signed E-Stamp upload & activation, formal Pakistani notice generator, and
 * parties/witnesses ledger) with the Private Document Vault.
 */

import { useRef, useState } from "react";
import {
  AlertTriangle,
  BrainCircuit,
  CheckCircle2,
  Download,
  ExternalLink,
  FileCheck2,
  FilePlus2,
  FileText,
  Loader2,
  Lock,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Upload,
} from "lucide-react";

import {
  ApiError,
  deleteLeaseVaultDocument,
  formatPKR,
  generateLeaseNotice,
  ingestLeaseAI,
  uploadLeaseVaultDocument,
  uploadSignedLease,
} from "@/lib/api";
import {
  formatLeaseDate,
  getNoticeTypeDescription,
  getVaultCategoryLabel,
  NOTICE_TYPE_OPTIONS,
  VAULT_CATEGORY_OPTIONS,
} from "@/lib/leaseMeta";
import { createClient } from "@/lib/supabase/client";
import type {
  LeaseDetail,
  NoticeType,
  VaultDocCategory,
} from "@/types";

type AiIndexingState =
  | { status: "idle" }
  | { status: "indexing" }
  | {
      status: "indexed";
      clausesStored: number;
      piiRedactions: number;
      ocrPages: number;
    }
  | { status: "failed"; error: string };

interface LeaseAgreementVaultTabProps {
  lease: LeaseDetail;
  currentUserId: string;
  isLandlord: boolean;
  onRefresh: () => Promise<void>;
  onBanner: (message: string) => void;
  onOpenAiTab?: () => void;
}

export function LeaseAgreementVaultTab({
  lease,
  currentUserId,
  isLandlord,
  onRefresh,
  onBanner,
  onOpenAiTab,
}: LeaseAgreementVaultTabProps) {
  const signedInputRef = useRef<HTMLInputElement | null>(null);
  const vaultFileRef = useRef<HTMLInputElement | null>(null);

  const [uploadingSigned, setUploadingSigned] = useState(false);
  const [signedError, setSignedError] = useState<string | null>(null);
  const [aiIndexing, setAiIndexing] = useState<AiIndexingState>({
    status: "idle",
  });

  // Official Notices generator state
  const [noticeType, setNoticeType] = useState<NoticeType>(
    "police_registration_sheet"
  );
  const [effectiveDate, setEffectiveDate] = useState<string>(lease.end_date);
  const [noticeReason, setNoticeReason] = useState<string>("");
  const [renewalMonths, setRenewalMonths] = useState<string>(
    String(lease.duration_months || 11)
  );
  const [renewalIncrement, setRenewalIncrement] = useState<string>(
    String(lease.annual_increment_pct ?? 10)
  );
  const [noticeNotes, setNoticeNotes] = useState<string>("");
  const [generatingNotice, setGeneratingNotice] = useState(false);
  const [noticeError, setNoticeError] = useState<string | null>(null);

  // Private Vault uploader state
  const [showVaultUpload, setShowVaultUpload] = useState(false);
  const [vaultCategory, setVaultCategory] =
    useState<VaultDocCategory>("police_verification_receipt");
  const [vaultTitle, setVaultTitle] = useState<string>("");
  const [vaultFile, setVaultFile] = useState<File | null>(null);
  const [uploadingVault, setUploadingVault] = useState(false);
  const [vaultError, setVaultError] = useState<string | null>(null);
  const [deletingDocId, setDeletingDocId] = useState<string | null>(null);

  const proposedRenewalRent = Math.round(
    lease.monthly_rent * (1 + (Number(renewalIncrement) || 0) / 100)
  );

  async function getToken(): Promise<string> {
    const {
      data: { session },
    } = await createClient().auth.getSession();
    if (!session?.access_token) {
      throw new Error("Session expired. Sign in again to continue.");
    }
    return session.access_token;
  }

  async function runPostUploadAiIndexing(tokenOverride?: string) {
    setAiIndexing({ status: "indexing" });
    try {
      const token = tokenOverride ?? (await getToken());
      const res = await ingestLeaseAI(token, lease.id);
      setAiIndexing({
        status: "indexed",
        clausesStored: res.clauses_stored,
        piiRedactions: res.total_pii_redactions,
        ocrPages: res.ocr_pages_count,
      });
    } catch (err) {
      const detail =
        err instanceof ApiError || err instanceof Error
          ? err.message
          : "Smart Lease AI indexing did not finish. The legal ML service may still be waking up.";
      setAiIndexing({ status: "failed", error: detail });
    }
  }

  async function handleSignedFileChange(file: File | null) {
    if (!file) return;
    setUploadingSigned(true);
    setSignedError(null);
    let activeToken: string | null = null;
    try {
      const token = await getToken();
      activeToken = token;
      const result = await uploadSignedLease(token, lease.id, file);
      await onRefresh();
      onBanner(
        `Signed E-Stamp lease activated. Property marked occupied and ${result.rent_payments_generated} monthly rent rows scheduled.`
      );
    } catch (err) {
      setSignedError(
        err instanceof ApiError || err instanceof Error
          ? err.message
          : "Could not upload signed lease PDF."
      );
      return;
    } finally {
      setUploadingSigned(false);
      if (signedInputRef.current) signedInputRef.current.value = "";
    }

    // Drive Smart Lease AI indexing explicitly from the client (Vercel serverless-safe)
    if (activeToken) {
      await runPostUploadAiIndexing(activeToken);
    }
  }

  async function handleGenerateNotice(e: React.FormEvent) {
    e.preventDefault();
    setGeneratingNotice(true);
    setNoticeError(null);
    try {
      const token = await getToken();
      const res = await generateLeaseNotice(token, lease.id, {
        notice_type: noticeType,
        effective_date:
          noticeType === "notice_to_vacate" ? effectiveDate || null : null,
        reason: noticeType === "notice_to_vacate" ? noticeReason || null : null,
        renewal_months:
          noticeType === "renewal_offer"
            ? Number.parseInt(renewalMonths, 10) || lease.duration_months
            : null,
        proposed_increment_pct:
          noticeType === "renewal_offer"
            ? Number(renewalIncrement)
            : null,
        custom_notes: noticeNotes || null,
      });
      setNoticeReason("");
      setNoticeNotes("");
      await onRefresh();
      onBanner(
        `${res.document.title} generated, saved to your private vault, and shared to the lease chat record.`
      );
    } catch (err) {
      setNoticeError(
        err instanceof ApiError || err instanceof Error
          ? err.message
          : "Could not generate official notice PDF."
      );
    } finally {
      setGeneratingNotice(false);
    }
  }

  async function handleVaultUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!vaultFile || !vaultTitle.trim()) {
      setVaultError("Add a document title and choose a PDF or image file.");
      return;
    }
    setUploadingVault(true);
    setVaultError(null);
    try {
      const token = await getToken();
      await uploadLeaseVaultDocument(
        token,
        lease.id,
        vaultCategory,
        vaultTitle.trim(),
        vaultFile
      );
      setVaultTitle("");
      setVaultFile(null);
      if (vaultFileRef.current) vaultFileRef.current.value = "";
      setShowVaultUpload(false);
      await onRefresh();
      onBanner("Document archived in the private lease vault.");
    } catch (err) {
      setVaultError(
        err instanceof ApiError || err instanceof Error
          ? err.message
          : "Could not upload document to vault."
      );
    } finally {
      setUploadingVault(false);
    }
  }

  async function handleVaultDelete(docId: string, title: string) {
    setDeletingDocId(docId);
    setVaultError(null);
    try {
      const token = await getToken();
      await deleteLeaseVaultDocument(token, lease.id, docId);
      await onRefresh();
      onBanner(`Removed "${title}" from the private vault.`);
    } catch (err) {
      setVaultError(
        err instanceof ApiError || err instanceof Error
          ? err.message
          : "Could not delete vault document."
      );
    } finally {
      setDeletingDocId(null);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-12 items-start">
      {/* Left 7 Columns: Executed Lease Folio + Official Notices + Parties Ledger */}
      <div className="lg:col-span-7 space-y-6">
        {/* Executed Lease Documents */}
        <section className="rounded-lg border border-border bg-white overflow-hidden">
          <div className="border-b border-border bg-background px-5 py-3.5 flex items-center justify-between gap-3">
            <div>
              <h2 className="font-heading text-sm font-semibold text-foreground">
                Rental agreement documents
              </h2>
              <p className="text-xs text-muted-foreground">
                Print the pre-filled lease draft on stamp paper, sign with two
                witnesses, then upload the signed PDF to start the tenancy.
              </p>
            </div>
          </div>

          <div className="divide-y divide-[var(--divider)]">
            {/* Row 1: Dynamic-Term Draft PDF */}
            <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-4">
              <div className="flex items-start gap-3 min-w-0">
                <FileText
                  className="h-5 w-5 shrink-0 text-primary mt-0.5"
                  aria-hidden="true"
                />
                <div className="min-w-0">
                  <p className="text-sm font-medium text-foreground">
                    {lease.duration_months}-Month Lease Draft (Auto-filled)
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Includes verified CNIC details, landlord bank IBAN, local
                    rent-law terms, and two witness sections.
                  </p>
                </div>
              </div>
              {lease.draft_pdf_url ? (
                <a
                  href={lease.draft_pdf_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-md border border-primary bg-white px-3.5 py-2 text-xs font-medium text-primary hover:bg-[var(--primary-soft)]"
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  Download draft PDF
                </a>
              ) : (
                <span className="text-xs text-muted-foreground">Draft unavailable</span>
              )}
            </div>

            {/* Row 2: Signed E-Stamp Lease Activation */}
            <div className="px-5 py-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-start gap-3 min-w-0">
                  <FileCheck2
                    className={`h-5 w-5 shrink-0 mt-0.5 ${
                      lease.signed_pdf_url
                        ? "text-primary"
                        : "text-[var(--brass)]"
                    }`}
                    aria-hidden="true"
                  />
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-foreground">
                      Signed E-Stamp Lease Agreement
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {lease.signed_at
                        ? `Activated on ${formatLeaseDate(lease.signed_at)} with ${lease.payments_count} monthly rent rows scheduled.`
                        : isLandlord
                          ? `Uploading the signed PDF activates the lease, marks the property occupied, and creates ${lease.duration_months} monthly rent rows.`
                          : "Awaiting landlord upload of the signed E-Stamp lease PDF."}
                    </p>
                  </div>
                </div>

                {lease.signed_pdf_url && (
                  <a
                    href={lease.signed_pdf_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 rounded-md bg-primary px-3.5 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)]"
                  >
                    <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                    View signed lease
                  </a>
                )}
              </div>

              {isLandlord &&
                lease.status !== "terminated" &&
                lease.status !== "expired" && (
                  <div className="rounded-md border border-dashed border-primary/35 bg-background px-4 py-3.5 flex flex-wrap items-center justify-between gap-3">
                    <div className="text-xs text-muted-foreground">
                      {lease.signed_pdf_url
                        ? "Need to replace the executed copy? Upload a revised signed PDF (max 4 MB)."
                        : "Ready to activate? Upload the scanned or digital signed E-Stamp PDF (max 4 MB)."}
                    </div>
                    <input
                      ref={signedInputRef}
                      type="file"
                      accept="application/pdf,.pdf"
                      className="hidden"
                      onChange={(e) =>
                        void handleSignedFileChange(
                          e.target.files?.[0] ?? null
                        )
                      }
                    />
                    <button
                      type="button"
                      disabled={uploadingSigned}
                      onClick={() => signedInputRef.current?.click()}
                      className="inline-flex items-center gap-1.5 rounded-md bg-primary px-3.5 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] disabled:opacity-60"
                    >
                      {uploadingSigned ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Upload className="h-3.5 w-3.5" />
                      )}
                      {uploadingSigned
                        ? "Activating lease..."
                        : lease.signed_pdf_url
                          ? "Replace signed PDF"
                          : "Upload signed lease"}
                    </button>
                  </div>
                )}

              {/* Inline Smart Lease AI Indexing Status Banner (Serverless-Safe) */}
              {aiIndexing.status === "indexing" && (
                <div
                  role="status"
                  aria-live="polite"
                  className="flex flex-wrap items-start justify-between gap-3 rounded-md border border-primary/25 bg-[var(--primary-soft)] px-4 py-3 text-xs text-primary"
                >
                  <div className="flex items-start gap-2.5 max-w-[64ch]">
                    <Loader2
                      className="h-4 w-4 shrink-0 animate-spin mt-0.5"
                      aria-hidden="true"
                    />
                    <div className="space-y-0.5">
                      <p className="font-semibold">
                        Indexing lease clauses for Smart Lease AI...
                      </p>
                      <p className="text-muted-foreground leading-relaxed">
                        Your lease is already active. Scrubbing CNIC and IBAN
                        identifiers and embedding clauses for statutory audit
                        and Q&amp;A.
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {aiIndexing.status === "indexed" && (
                <div
                  role="status"
                  className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-primary/30 bg-[var(--primary-soft)] px-4 py-3 text-xs text-primary"
                >
                  <div className="flex items-start gap-2.5 max-w-[60ch]">
                    <ShieldCheck
                      className="h-4 w-4 shrink-0 mt-0.5"
                      aria-hidden="true"
                    />
                    <div className="space-y-0.5">
                      <p className="font-semibold">
                        Smart Lease AI indexing complete
                      </p>
                      <p className="tabular-nums text-muted-foreground">
                        Indexed {aiIndexing.clausesStored} clauses with{" "}
                        {aiIndexing.piiRedactions} personal identifiers redacted
                        {aiIndexing.ocrPages > 0
                          ? ` (${aiIndexing.ocrPages} scanned page${aiIndexing.ocrPages === 1 ? "" : "s"} OCR-transcribed)`
                          : ""}
                        .
                      </p>
                    </div>
                  </div>

                  {onOpenAiTab && (
                    <button
                      type="button"
                      onClick={onOpenAiTab}
                      className="inline-flex items-center gap-1.5 rounded-md border border-primary bg-white px-3 py-1.5 text-xs font-medium text-primary hover:bg-primary hover:text-white transition-colors"
                    >
                      <BrainCircuit className="h-3.5 w-3.5" aria-hidden="true" />
                      Open Smart Lease AI
                    </button>
                  )}
                </div>
              )}

              {aiIndexing.status === "failed" && (
                <div
                  role="alert"
                  className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[var(--brass)]/40 bg-[var(--brass-soft)] px-4 py-3 text-xs text-[var(--brass-ink)]"
                >
                  <div className="flex items-start gap-2.5 max-w-[58ch]">
                    <AlertTriangle
                      className="h-4 w-4 shrink-0 text-[var(--brass)] mt-0.5"
                      aria-hidden="true"
                    />
                    <div className="space-y-0.5">
                      <p className="font-semibold text-[var(--brass-ink)]">
                        Lease activated, but Smart Lease AI indexing paused
                      </p>
                      <p className="leading-relaxed">
                        {aiIndexing.error} Retry once the legal ML service
                        finishes warming up.
                      </p>
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => void runPostUploadAiIndexing()}
                    className="inline-flex items-center gap-1.5 rounded-md border border-[var(--brass)]/50 bg-white px-3 py-1.5 text-xs font-medium text-[var(--brass-ink)] hover:bg-[#FEF3C7] transition-colors shrink-0"
                  >
                    <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                    Retry AI Indexing
                  </button>
                </div>
              )}

              {signedError && (
                <div
                  role="alert"
                  className="rounded-md border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-3.5 py-2 text-xs text-[var(--destructive-ink)]"
                >
                  {signedError}
                </div>
              )}
            </div>
          </div>
        </section>

        {/* Official Legal Notices & Registration Packets */}
        <section className="rounded-lg border border-border bg-white overflow-hidden">
          <div className="border-b border-border bg-background px-5 py-3.5">
            <h2 className="font-heading text-sm font-semibold text-foreground">
              Official notices and filing packets
            </h2>
            <p className="text-xs text-muted-foreground">
              Generate print-ready Pakistani tenancy documents. Every generated
              PDF is archived in your vault and logged in lease messages.
            </p>
          </div>

          <form onSubmit={handleGenerateNotice} className="p-5 space-y-4">
            <div className="grid gap-2 sm:grid-cols-3">
              {NOTICE_TYPE_OPTIONS.map((opt) => {
                const selected = noticeType === opt.value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => setNoticeType(opt.value)}
                    className={`rounded-md border px-3 py-2.5 text-left transition-colors ${
                      selected
                        ? "border-primary bg-[var(--primary-soft)] text-primary"
                        : "border-border bg-white text-foreground hover:bg-background"
                    }`}
                  >
                    <p className="text-xs font-semibold leading-snug">
                      {opt.label}
                    </p>
                  </button>
                );
              })}
            </div>

            <p className="text-xs text-muted-foreground leading-relaxed max-w-[68ch]">
              {getNoticeTypeDescription(noticeType, lease.jurisdiction)}
            </p>

            {noticeType === "notice_to_vacate" && (
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <label
                    htmlFor="vacate-date"
                    className="block text-xs font-medium text-foreground"
                  >
                    Requested handover date
                  </label>
                  <input
                    id="vacate-date"
                    type="date"
                    value={effectiveDate}
                    onChange={(e) => setEffectiveDate(e.target.value)}
                    className="w-full rounded-md border border-input bg-white px-3 py-1.5 text-xs text-foreground focus:border-primary focus:outline-none"
                  />
                </div>
                <div className="space-y-1">
                  <label
                    htmlFor="vacate-reason"
                    className="block text-xs font-medium text-foreground"
                  >
                    Reason (optional)
                  </label>
                  <input
                    id="vacate-reason"
                    type="text"
                    placeholder="e.g., End of term or personal residence"
                    value={noticeReason}
                    onChange={(e) => setNoticeReason(e.target.value)}
                    className="w-full rounded-md border border-input bg-white px-3 py-1.5 text-xs text-foreground focus:border-primary focus:outline-none"
                  />
                </div>
              </div>
            )}

            {noticeType === "renewal_offer" && (
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="space-y-1">
                  <label
                    htmlFor="renewal-months"
                    className="block text-xs font-medium text-foreground"
                  >
                    Renewal term (months)
                  </label>
                  <input
                    id="renewal-months"
                    type="number"
                    min={1}
                    max={60}
                    value={renewalMonths}
                    onChange={(e) => setRenewalMonths(e.target.value)}
                    className="w-full rounded-md border border-input bg-white px-3 py-1.5 text-xs tabular-nums text-foreground focus:border-primary focus:outline-none"
                  />
                </div>
                <div className="space-y-1">
                  <label
                    htmlFor="renewal-inc"
                    className="block text-xs font-medium text-foreground"
                  >
                    Yearly rent increase (%)
                  </label>
                  <input
                    id="renewal-inc"
                    type="number"
                    min={0}
                    max={50}
                    step="0.5"
                    value={renewalIncrement}
                    onChange={(e) => setRenewalIncrement(e.target.value)}
                    className="w-full rounded-md border border-input bg-white px-3 py-1.5 text-xs tabular-nums text-foreground focus:border-primary focus:outline-none"
                  />
                </div>
                <div className="rounded-md border border-border bg-background px-3 py-1.5">
                  <p className="text-[11px] text-muted-foreground">Proposed rent</p>
                  <p className="text-xs font-semibold tabular-nums text-primary">
                    {formatPKR(proposedRenewalRent)} / month
                  </p>
                </div>
              </div>
            )}

            <div className="space-y-1">
              <label
                htmlFor="notice-notes"
                className="block text-xs font-medium text-foreground"
              >
                Additional notes (optional)
              </label>
              <input
                id="notice-notes"
                type="text"
                placeholder="Any specific filing or handover instructions"
                value={noticeNotes}
                onChange={(e) => setNoticeNotes(e.target.value)}
                className="w-full rounded-md border border-input bg-white px-3 py-1.5 text-xs text-foreground focus:border-primary focus:outline-none"
              />
            </div>

            {noticeError && (
              <div
                role="alert"
                className="rounded-md border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-3 py-2 text-xs text-[var(--destructive-ink)]"
              >
                {noticeError}
              </div>
            )}

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={generatingNotice}
                className="inline-flex items-center gap-1.5 rounded-md bg-primary px-4 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] disabled:opacity-60"
              >
                {generatingNotice ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <FilePlus2 className="h-3.5 w-3.5" />
                )}
                {generatingNotice ? "Generating PDF..." : "Generate PDF packet"}
              </button>
            </div>
          </form>
        </section>

        {/* Parties & Two Witnesses Ledger */}
        <section className="rounded-lg border border-border bg-white overflow-hidden">
          <div className="border-b border-border bg-background px-5 py-3">
            <h2 className="font-heading text-sm font-semibold text-foreground">
              Contracting parties and witnesses
            </h2>
          </div>

          <div className="grid gap-px bg-border sm:grid-cols-2">
            <div className="bg-white p-4 space-y-1">
              <p className="text-xs font-medium text-muted-foreground">Landlord</p>
              <p className="text-sm font-semibold text-foreground">
                {lease.landlord?.full_name || "Landlord"}
              </p>
              {lease.landlord?.father_or_husband_name && (
                <p className="text-xs text-muted-foreground">
                  Father / Husband: {lease.landlord.father_or_husband_name}
                </p>
              )}
              <p className="text-xs tabular-nums text-muted-foreground">
                CNIC: {lease.landlord?.cnic || "Not added"}
              </p>
              {lease.landlord?.iban && (
                <p className="text-xs tabular-nums text-muted-foreground">
                  {lease.landlord.bank_name || "Bank"}: {lease.landlord.iban}
                </p>
              )}
            </div>

            <div className="bg-white p-4 space-y-1">
              <p className="text-xs font-medium text-muted-foreground">Tenant</p>
              <p className="text-sm font-semibold text-foreground">
                {lease.tenant?.full_name || "Tenant"}
              </p>
              {lease.tenant?.father_or_husband_name && (
                <p className="text-xs text-muted-foreground">
                  Father / Husband: {lease.tenant.father_or_husband_name}
                </p>
              )}
              <p className="text-xs tabular-nums text-muted-foreground">
                CNIC: {lease.tenant?.cnic || "Not added"}
              </p>
              {lease.tenant?.phone && (
                <p className="text-xs tabular-nums text-muted-foreground">
                  Phone: {lease.tenant.phone}
                </p>
              )}
            </div>

            {lease.guarantors.map((w, idx) => (
              <div key={`${w.cnic}-${idx}`} className="bg-white p-4 space-y-1">
                <p className="text-xs font-medium text-muted-foreground">
                  Witness {idx + 1} ({w.relation})
                </p>
                <p className="text-sm font-medium text-foreground">{w.name}</p>
                <p className="text-xs tabular-nums text-muted-foreground">
                  CNIC: {w.cnic}
                </p>
                <p className="text-xs tabular-nums text-muted-foreground">
                  {w.phone}
                </p>
              </div>
            ))}
          </div>
        </section>
      </div>

      {/* Right 5 Columns: Private Document Vault */}
      <aside className="lg:col-span-5 rounded-lg border border-border bg-white overflow-hidden">
        <div className="border-b border-border bg-background px-5 py-3.5 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Lock className="h-4 w-4 text-primary" aria-hidden="true" />
            <div>
              <h2 className="font-heading text-sm font-semibold text-foreground">
                Private document vault
              </h2>
              <p className="text-[11px] text-muted-foreground">
                Private files — only visible to landlord and tenant
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => {
              setShowVaultUpload((prev) => !prev);
              setVaultError(null);
            }}
            className="rounded-md border border-input bg-white px-2.5 py-1.5 text-xs font-medium text-foreground hover:bg-[var(--primary-soft)]"
          >
            {showVaultUpload ? "Close" : "Upload file"}
          </button>
        </div>

        {showVaultUpload && (
          <form
            onSubmit={handleVaultUpload}
            className="border-b border-border bg-background/70 p-4 space-y-3"
          >
            <div className="space-y-1">
              <label
                htmlFor="vault-category"
                className="block text-xs font-medium text-foreground"
              >
                Category
              </label>
              <select
                id="vault-category"
                value={vaultCategory}
                onChange={(e) =>
                  setVaultCategory(e.target.value as VaultDocCategory)
                }
                className="w-full rounded-md border border-input bg-white px-2.5 py-1.5 text-xs text-foreground focus:border-primary focus:outline-none"
              >
                {VAULT_CATEGORY_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1">
              <label
                htmlFor="vault-title"
                className="block text-xs font-medium text-foreground"
              >
                Document title
              </label>
              <input
                id="vault-title"
                type="text"
                required
                placeholder="e.g., Khidmat Markaz Police Receipt"
                value={vaultTitle}
                onChange={(e) => setVaultTitle(e.target.value)}
                className="w-full rounded-md border border-input bg-white px-2.5 py-1.5 text-xs text-foreground focus:border-primary focus:outline-none"
              />
            </div>

            <div className="space-y-1">
              <label
                htmlFor="vault-file"
                className="block text-xs font-medium text-foreground"
              >
                PDF or photo (max 4 MB; photos auto-optimized)
              </label>
              <input
                id="vault-file"
                ref={vaultFileRef}
                type="file"
                accept=".pdf,.png,.jpg,.jpeg,.webp"
                onChange={(e) => setVaultFile(e.target.files?.[0] ?? null)}
                className="block w-full text-xs text-muted-foreground file:mr-3 file:rounded file:border file:border-input file:bg-white file:px-2.5 file:py-1 file:text-xs file:font-medium file:text-foreground"
              />
            </div>

            <button
              type="submit"
              disabled={uploadingVault}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-md bg-primary px-3 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] disabled:opacity-60"
            >
              {uploadingVault ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Upload className="h-3.5 w-3.5" />
              )}
              {uploadingVault ? "Uploading..." : "Save to vault"}
            </button>
          </form>
        )}

        {vaultError && (
          <div
            role="alert"
            className="mx-4 mt-3 rounded-md border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-3 py-2 text-xs text-[var(--destructive-ink)]"
          >
            {vaultError}
          </div>
        )}

        {lease.vault_documents.length === 0 ? (
          <div className="p-6 text-center space-y-2">
            <p className="text-sm font-medium text-foreground">
              No vault records yet
            </p>
            <p className="text-xs text-muted-foreground">
              Upload stamp receipts, police verification slips, or utility meter
              photos to keep an auditable tenancy record.
            </p>
          </div>
        ) : (
          <ul className="divide-y divide-[var(--divider)]">
            {lease.vault_documents.map((doc) => {
              const canDelete =
                isLandlord || doc.uploaded_by === currentUserId;
              const isBusy = deletingDocId === doc.id;

              return (
                <li
                  key={doc.id}
                  className="px-5 py-3.5 flex items-start justify-between gap-3"
                >
                  <div className="min-w-0 space-y-1">
                    <p className="text-xs font-semibold text-foreground truncate">
                      {doc.title}
                    </p>
                    <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
                      <span className="rounded border border-border bg-background px-1.5 py-0.5 text-muted-foreground">
                        {getVaultCategoryLabel(doc.category)}
                      </span>
                      {doc.created_at && (
                        <span>{formatLeaseDate(doc.created_at)}</span>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-1.5 shrink-0">
                    {doc.signed_url ? (
                      <a
                        href={doc.signed_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="rounded border border-input bg-white px-2.5 py-1 text-[11px] font-medium text-primary hover:bg-[var(--primary-soft)]"
                      >
                        Open
                      </a>
                    ) : (
                      <button
                        type="button"
                        onClick={() => void onRefresh()}
                        className="rounded border border-input bg-background px-2.5 py-1 text-[11px] font-medium text-muted-foreground hover:text-foreground"
                        title="Refresh document link"
                      >
                        Retry link
                      </button>
                    )}
                    {canDelete && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleVaultDelete(doc.id, doc.title)}
                        className="rounded p-1.5 text-muted-foreground hover:bg-[var(--destructive-soft)] hover:text-[var(--destructive-ink)] disabled:opacity-50"
                        title="Remove from vault"
                        aria-label={`Delete ${doc.title}`}
                      >
                        {isBusy ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Trash2 className="h-3.5 w-3.5" />
                        )}
                      </button>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        )}

        <div className="border-t border-[var(--divider)] bg-background px-5 py-3 flex items-center gap-2 text-[11px] text-muted-foreground">
          <CheckCircle2 className="h-3.5 w-3.5 text-[var(--jade)] shrink-0" />
          <span>
            {lease.vault_documents.length} private file
            {lease.vault_documents.length === 1 ? "" : "s"} — only visible to
            landlord and tenant.
          </span>
        </div>
      </aside>
    </div>
  );
}
