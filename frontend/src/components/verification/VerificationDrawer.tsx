"use client";

/**
 * Rentillect — Side-by-Side Verification Inspection Drawer (Phase 3 / Module 4)
 *
 * Signature landlord review surface pairing private signed-URL CNIC/income
 * imagery with a field-by-field reconciliation ledger (Profile vs Gemini OCR)
 * highlighting matches in Chinar Forest green and mismatches in Stamp Crimson.
 * Includes manual override controls and an always-enabled acceptance action.
 */

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  FileCheck2,
  Loader2,
  ShieldAlert,
  X,
} from "lucide-react";

import {
  ApiError,
  fetchApplicationVerifications,
  formatPKR,
  overrideVerification,
} from "@/lib/api";
import {
  getVerificationStatusLabel,
  VERIFICATION_DOC_META,
} from "@/lib/applicationMeta";
import { createClient } from "@/lib/supabase/client";
import type {
  TenancyApplication,
  TenantVerification,
  VerificationDocType,
} from "@/types";

const DOC_TABS: VerificationDocType[] = [
  "cnic_front",
  "cnic_back",
  "income_proof",
];

interface VerificationDrawerProps {
  application: TenancyApplication | null;
  onClose: () => void;
  onApplicationRefresh: () => void;
  onAcceptApplication: (app: TenancyApplication) => void;
  onChangeStatus: (
    app: TenancyApplication,
    status: "shortlisted" | "rejected"
  ) => void;
  statusBusyId?: string | null;
}

export function VerificationDrawer({
  application,
  onClose,
  onApplicationRefresh,
  onAcceptApplication,
  onChangeStatus,
  statusBusyId,
}: VerificationDrawerProps) {
  const [activeDoc, setActiveDoc] = useState<VerificationDocType>("cnic_front");
  const [verifications, setVerifications] = useState<TenantVerification[]>([]);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [reviewNotes, setReviewNotes] = useState("");
  const [overriding, setOverriding] = useState<"verified" | "rejected" | null>(
    null
  );
  const [overrideFeedback, setOverrideFeedback] = useState<string | null>(null);

  const applicationId = application?.id;

  useEffect(() => {
    if (!applicationId) return;
    let mounted = true;
    setLoading(true);
    setLoadError(null);
    setOverrideFeedback(null);
    setReviewNotes("");

    createClient()
      .auth.getSession()
      .then(async ({ data: { session } }) => {
        if (!session?.access_token) {
          throw new Error("Session expired. Sign in again to inspect documents.");
        }
        return fetchApplicationVerifications(
          session.access_token,
          applicationId
        );
      })
      .then((rows) => {
        if (!mounted) return;
        setVerifications(rows);
        setActiveDoc((prev) =>
          rows.length > 0 && !rows.some((r) => r.document_type === prev)
            ? rows[0].document_type
            : prev
        );
      })
      .catch((err) => {
        if (mounted) {
          setLoadError(
            err instanceof Error
              ? err.message
              : "Could not load verification documents."
          );
        }
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, [applicationId]);

  useEffect(() => {
    if (!application) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [application, onClose]);

  if (!application) return null;

  const currentDoc = verifications.find((v) => v.document_type === activeDoc);
  const applicant = application.applicant;
  const isActionBusy = statusBusyId === application.id;

  async function handleOverride(decision: "verified" | "rejected") {
    if (!currentDoc) return;
    setOverriding(decision);
    setOverrideFeedback(null);
    setLoadError(null);

    try {
      const {
        data: { session },
      } = await createClient().auth.getSession();
      if (!session?.access_token) {
        throw new Error("Session expired. Sign in again.");
      }
      const updated = await overrideVerification(
        session.access_token,
        currentDoc.id,
        {
          status: decision,
          review_notes: reviewNotes.trim() || null,
        }
      );
      setVerifications((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item))
      );
      setOverrideFeedback(
        decision === "verified"
          ? "Document marked verified. Applicant Fit Score updated."
          : "Document marked rejected. Tenant can re-upload, and acceptance remains open."
      );
      setReviewNotes("");
      onApplicationRefresh();
    } catch (err) {
      setLoadError(
        err instanceof ApiError
          ? err.message
          : "Could not save manual override."
      );
    } finally {
      setOverriding(null);
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="verification-drawer-title"
      className="fixed inset-0 z-50 flex justify-end bg-[#13201B]/55"
    >
      <div
        className="flex-1"
        onClick={onClose}
        aria-hidden="true"
      />
      <aside className="relative flex h-full w-full max-w-4xl flex-col border-l border-[#D5DED8] bg-[#F7F8F6] text-[#13201B]">
        {/* Header */}
        <header className="flex items-start justify-between gap-4 border-b border-[#D5DED8] bg-white px-6 py-4">
          <div className="space-y-0.5 min-w-0">
            <h2
              id="verification-drawer-title"
              className="font-heading text-lg font-semibold text-[#13201B] truncate"
            >
              {applicant?.full_name || "Applicant"} — CNIC Check
            </h2>
            <p className="text-xs text-[#4C5E56] truncate">
              {application.property?.title}
              {applicant?.cnic ? ` (Profile CNIC ${applicant.cnic})` : ""}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close verification drawer"
            className="rounded-md p-1.5 text-[#4C5E56] hover:bg-[#EEF2EF] hover:text-[#13201B]"
          >
            <X className="h-4 w-4" />
          </button>
        </header>

        {/* Document Slot Tabs */}
        <div className="flex flex-wrap gap-1 border-b border-[#D5DED8] bg-white px-6">
          {DOC_TABS.map((docType) => {
            const found = verifications.find((v) => v.document_type === docType);
            const active = activeDoc === docType;
            return (
              <button
                key={docType}
                type="button"
                onClick={() => {
                  setActiveDoc(docType);
                  setOverrideFeedback(null);
                }}
                className={`inline-flex items-center gap-2 border-b-2 px-3 py-3 text-xs font-medium transition-colors ${
                  active
                    ? "border-[#0F3D2E] text-[#0F3D2E]"
                    : "border-transparent text-[#4C5E56] hover:text-[#13201B]"
                }`}
              >
                <span>{VERIFICATION_DOC_META[docType].title.replace("NADRA Smart ", "")}</span>
                <DocMiniDot status={found?.status} />
              </button>
            );
          })}
        </div>

        {/* Scrollable Inspection Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          {loadError && (
            <div
              role="alert"
              className="rounded-md border border-[#991B1B]/30 bg-[#FEF2F2] px-4 py-3 text-xs font-medium text-[#991B1B]"
            >
              {loadError}
            </div>
          )}

          {overrideFeedback && (
            <div className="rounded-md border border-[#0F3D2E]/25 bg-[#EDF4F0] px-4 py-2.5 text-xs font-medium text-[#0F3D2E]">
              {overrideFeedback}
            </div>
          )}

          {loading ? (
            <div className="flex items-center gap-2.5 rounded-lg border border-[#D5DED8] bg-white p-10 text-sm text-[#4C5E56]">
              <Loader2 className="h-4 w-4 animate-spin text-[#0F3D2E]" />
              <span>Loading CNIC photos and details...</span>
            </div>
          ) : !currentDoc ? (
            <div className="rounded-lg border border-[#D5DED8] bg-white p-8 space-y-2">
              <p className="font-heading text-sm font-semibold text-[#13201B]">
                {VERIFICATION_DOC_META[activeDoc].title} not uploaded yet
              </p>
              <p className="text-xs text-[#4C5E56] max-w-[58ch]">
                The tenant has not uploaded this document yet. You can still
                shortlist or accept the application and collect physical copies
                at Kiraya Nama signing.
              </p>
            </div>
          ) : (
            <div className="grid gap-6 lg:grid-cols-12 items-start">
              {/* Left Pane: Signed Private Document Photo */}
              <div className="lg:col-span-6 space-y-3">
                <div className="rounded-lg border border-[#D5DED8] bg-white overflow-hidden">
                  <div className="flex items-center justify-between border-b border-[#E6ECE8] px-4 py-2.5">
                    <span className="text-xs font-medium text-[#13201B]">
                      Private document photo
                    </span>
                    {currentDoc.signed_url && (
                      <a
                        href={currentDoc.signed_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-xs font-medium text-[#0F3D2E] hover:underline"
                      >
                        Full view
                        <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </a>
                    )}
                  </div>

                  <div className="bg-[#13201B] flex items-center justify-center min-h-[260px] max-h-[380px] overflow-hidden">
                    {currentDoc.signed_url ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={currentDoc.signed_url}
                        alt={VERIFICATION_DOC_META[activeDoc].title}
                        className="w-full h-full max-h-[380px] object-contain"
                      />
                    ) : (
                      <p className="p-6 text-xs text-[#9fc2b3]">
                        Signed preview unavailable.
                      </p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#E6ECE8] bg-[#F7F8F6] px-4 py-2 text-[11px] tabular-nums text-[#4C5E56]">
                    <span>
                      Photo quality:{" "}
                      {currentDoc.quality_passed ? "Clear" : "Needs clearer photo"}
                    </span>
                    <span>
                      Auto-read accuracy:{" "}
                      {currentDoc.extraction_confidence != null
                        ? `${Math.round(currentDoc.extraction_confidence * 100)}%`
                        : "—"}
                    </span>
                  </div>
                </div>

                {/* Witnesses Snapshot */}
                <div className="rounded-lg border border-[#D5DED8] bg-white p-4 space-y-2.5">
                  <h3 className="font-heading text-xs font-semibold text-[#13201B]">
                    Submitted Kiraya Nama witnesses ({application.guarantors.length})
                  </h3>
                  <div className="divide-y divide-[#E6ECE8] text-xs">
                    {application.guarantors.map((g, idx) => (
                      <div
                        key={`${g.cnic}-${idx}`}
                        className="py-2 first:pt-0 last:pb-0 flex flex-wrap items-center justify-between gap-2"
                      >
                        <div>
                          <p className="font-medium text-[#13201B]">
                            {g.name}{" "}
                            <span className="font-normal text-[#4C5E56]">
                              ({g.relation})
                            </span>
                          </p>
                          <p className="tabular-nums text-[11px] text-[#4C5E56]">
                            CNIC {g.cnic}, {g.phone}
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* Right Pane: Side-by-Side Field Reconciliation Ledger */}
              <div className="lg:col-span-6 space-y-4">
                <div className="rounded-lg border border-[#D5DED8] bg-white overflow-hidden">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E6ECE8] px-4 py-3">
                    <h3 className="font-heading text-sm font-semibold text-[#13201B]">
                      Profile vs CNIC comparison
                    </h3>
                    <VerdictBadge
                      status={currentDoc.status}
                      expired={currentDoc.is_cnic_expired}
                    />
                  </div>

                  {currentDoc.cross_ref_scores?.reason && (
                    <div className="border-b border-[#E6ECE8] bg-[#F7F8F6] px-4 py-2 text-xs text-[#4C5E56]">
                      {currentDoc.cross_ref_scores.reason}
                    </div>
                  )}

                  {activeDoc === "income_proof" ? (
                    <IncomeReconciliationTable
                      profileName={applicant?.full_name}
                      statedIncome={application.monthly_income}
                      statedEmployer={application.employer_or_institution}
                      extracted={currentDoc.extracted_data}
                      nameRatio={currentDoc.cross_ref_scores?.name_ratio}
                    />
                  ) : (
                    <CnicReconciliationTable
                      applicant={applicant}
                      extracted={currentDoc.extracted_data}
                      scores={currentDoc.cross_ref_scores}
                      isExpired={currentDoc.is_cnic_expired}
                    />
                  )}
                </div>

                {/* Landlord Manual Override Controls */}
                <div className="rounded-lg border border-[#D5DED8] bg-white p-4 space-y-3">
                  <div className="space-y-0.5">
                    <h3 className="font-heading text-sm font-semibold text-[#13201B]">
                      Landlord manual override
                    </h3>
                    <p className="text-xs text-[#4C5E56]">
                      Confirm or reject this document after visually inspecting
                      the photo. Recalculates the Advisory Fit Score immediately.
                    </p>
                  </div>

                  {currentDoc.review_notes && (
                    <p className="rounded border border-[#E6ECE8] bg-[#F7F8F6] px-3 py-2 text-xs text-[#4C5E56]">
                      Previous note: {currentDoc.review_notes}
                    </p>
                  )}

                  <textarea
                    rows={2}
                    value={reviewNotes}
                    onChange={(e) => setReviewNotes(e.target.value)}
                    placeholder="Optional inspection note (e.g. Verified against physical smart card)..."
                    className="w-full rounded-md border border-[#CBD6CF] bg-white px-3 py-2 text-xs text-[#13201B] placeholder:text-[#4C5E56]/60 focus:border-[#0F3D2E] focus:outline-none"
                  />

                  <div className="flex flex-wrap items-center gap-2.5">
                    <button
                      type="button"
                      disabled={overriding !== null}
                      onClick={() => void handleOverride("verified")}
                      className="inline-flex items-center gap-1.5 rounded-md bg-[#0F3D2E] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#1F5C48] disabled:opacity-60"
                    >
                      {overriding === "verified" ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <FileCheck2 className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                      Mark verified
                    </button>
                    <button
                      type="button"
                      disabled={overriding !== null}
                      onClick={() => void handleOverride("rejected")}
                      className="inline-flex items-center gap-1.5 rounded-md border border-[#991B1B]/35 bg-[#FEF2F2] px-3.5 py-2 text-xs font-medium text-[#991B1B] hover:bg-[#FEE2E2] disabled:opacity-60"
                    >
                      {overriding === "rejected" ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                      Reject document
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Always-Enabled Decision Footer (Zero Gatekeeping) */}
        <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-[#D5DED8] bg-white px-6 py-4">
          <div className="flex items-center gap-2">
            {application.status !== "shortlisted" &&
              application.status !== "accepted" &&
              application.status !== "withdrawn" && (
                <button
                  type="button"
                  disabled={isActionBusy}
                  onClick={() => onChangeStatus(application, "shortlisted")}
                  className="rounded-md border border-[#CBD6CF] bg-white px-3.5 py-2 text-xs font-medium text-[#13201B] hover:bg-[#F7F8F6] disabled:opacity-60"
                >
                  Shortlist
                </button>
              )}
            {application.status !== "rejected" &&
              application.status !== "withdrawn" &&
              application.status !== "accepted" &&
              !application.lease_id && (
                <button
                  type="button"
                  disabled={isActionBusy}
                  onClick={() => onChangeStatus(application, "rejected")}
                  className="rounded-md border border-[#991B1B]/30 bg-white px-3.5 py-2 text-xs font-medium text-[#991B1B] hover:bg-[#FEF2F2] disabled:opacity-60"
                >
                  Decline
                </button>
              )}
          </div>

          {application.lease_id ? (
            <Link
              href={`/landlord/leases/${application.lease_id}`}
              onClick={onClose}
              className="inline-flex items-center gap-2 rounded-md bg-[#0F3D2E] px-4 py-2 text-xs font-medium text-white hover:bg-[#1F5C48]"
            >
              {application.lease_status === "active"
                ? "Open active lease"
                : "Open lease draft"}
            </Link>
          ) : (
            <button
              type="button"
              disabled={isActionBusy || application.status === "withdrawn"}
              onClick={() => onAcceptApplication(application)}
              className="inline-flex items-center gap-2 rounded-md bg-[#0F3D2E] px-4 py-2 text-xs font-medium text-white hover:bg-[#1F5C48] disabled:opacity-60"
            >
              {isActionBusy && (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              )}
              {application.status === "accepted"
                ? `Draft ${application.intended_months}-month lease`
                : `Accept & draft ${application.intended_months}-month lease`}
            </button>
          )}
        </footer>
      </aside>
    </div>
  );
}

function CnicReconciliationTable({
  applicant,
  extracted,
  scores,
  isExpired,
}: {
  applicant: TenancyApplication["applicant"];
  extracted: Record<string, string | number | null | undefined>;
  scores?: TenantVerification["cross_ref_scores"];
  isExpired: boolean;
}) {
  const nameRatio = scores?.name_ratio;
  const nameTone: "match" | "warn" | "mismatch" | "neutral" =
    typeof nameRatio !== "number"
      ? "neutral"
      : nameRatio >= 85
        ? "match"
        : nameRatio >= 60
          ? "warn"
          : "mismatch";

  const cnicTone: "match" | "mismatch" | "neutral" =
    scores?.cnic_exact === 100
      ? "match"
      : scores?.cnic_exact === 0
        ? "mismatch"
        : "neutral";

  const fatherRatio = scores?.father_name_ratio;
  const fatherTone: "match" | "warn" | "mismatch" | "neutral" =
    typeof fatherRatio !== "number"
      ? "neutral"
      : fatherRatio >= 80
        ? "match"
        : fatherRatio >= 55
          ? "warn"
          : "mismatch";

  const rows: Array<{
    field: string;
    profileVal: string;
    ocrVal: string;
    badge?: string;
    tone: "match" | "warn" | "mismatch" | "neutral";
  }> = [
    {
      field: "Full name",
      profileVal: applicant?.full_name || "Not set",
      ocrVal: String(extracted.full_name || "Not shown on this side"),
      badge: typeof nameRatio === "number" ? `${Math.round(nameRatio)}%` : undefined,
      tone: nameTone,
    },
    {
      field: "13-digit CNIC",
      profileVal: applicant?.cnic || "Not set on profile",
      ocrVal: String(extracted.cnic_number || "Not detected"),
      badge:
        scores?.cnic_exact === 100
          ? "Exact match"
          : scores?.cnic_exact === 0
            ? "Mismatch"
            : undefined,
      tone: cnicTone,
    },
    {
      field: "Father / husband",
      profileVal: applicant?.father_or_husband_name || "Not set",
      ocrVal: String(extracted.father_or_husband_name || "Not shown"),
      badge:
        typeof fatherRatio === "number" ? `${Math.round(fatherRatio)}%` : undefined,
      tone: fatherTone,
    },
    {
      field: "CNIC expiry",
      profileVal: "Must be unexpired",
      ocrVal: String(extracted.date_of_expiry || "Not shown"),
      badge: isExpired ? "Expired" : extracted.date_of_expiry ? "Valid" : undefined,
      tone: isExpired ? "mismatch" : extracted.date_of_expiry ? "match" : "neutral",
    },
    {
      field: "Permanent address",
      profileVal: applicant?.permanent_address || "Not set",
      ocrVal: String(extracted.permanent_address || "Not shown on this side"),
      tone: "neutral",
    },
  ];

  return (
    <div className="divide-y divide-[#E6ECE8] text-xs">
      <div className="grid grid-cols-12 bg-[#F7F8F6] px-4 py-2 font-medium text-[#4C5E56]">
        <span className="col-span-3">Field</span>
        <span className="col-span-4">Profile record</span>
        <span className="col-span-5">Auto-read from CNIC</span>
      </div>
      {rows.map((row) => (
        <div
          key={row.field}
          className={`grid grid-cols-12 gap-2 px-4 py-2.5 items-start ${toneRowClass(
            row.tone
          )}`}
        >
          <span className="col-span-3 font-medium text-[#13201B]">
            {row.field}
          </span>
          <span className="col-span-4 break-words tabular-nums text-[#3e5048]">
            {row.profileVal}
          </span>
          <div className="col-span-5 space-y-1">
            <p className="break-words font-medium tabular-nums text-[#13201B]">
              {row.ocrVal}
            </p>
            {row.badge && (
              <span
                className={`inline-block rounded px-1.5 py-0.5 text-[10px] font-semibold ${toneBadgeClass(
                  row.tone
                )}`}
              >
                {row.badge}
              </span>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}

function IncomeReconciliationTable({
  profileName,
  statedIncome,
  statedEmployer,
  extracted,
  nameRatio,
}: {
  profileName?: string;
  statedIncome: number;
  statedEmployer?: string | null;
  extracted: Record<string, string | number | null | undefined>;
  nameRatio?: number | null;
}) {
  const nameTone: "match" | "warn" | "mismatch" | "neutral" =
    typeof nameRatio !== "number"
      ? "neutral"
      : nameRatio >= 85
        ? "match"
        : nameRatio >= 60
          ? "warn"
          : "mismatch";

  const extractedIncome =
    typeof extracted.monthly_income_pkr === "number"
      ? formatPKR(extracted.monthly_income_pkr)
      : "Not detected";

  return (
    <div className="divide-y divide-[#E6ECE8] text-xs">
      <div className="grid grid-cols-12 bg-[#F7F8F6] px-4 py-2 font-medium text-[#4C5E56]">
        <span className="col-span-3">Field</span>
        <span className="col-span-4">Application</span>
        <span className="col-span-5">Extracted document</span>
      </div>
      <div className={`grid grid-cols-12 gap-2 px-4 py-2.5 ${toneRowClass(nameTone)}`}>
        <span className="col-span-3 font-medium">Holder name</span>
        <span className="col-span-4">{profileName || "—"}</span>
        <div className="col-span-5 space-y-1">
          <p className="font-medium">{String(extracted.holder_name || "Not detected")}</p>
          {typeof nameRatio === "number" && (
            <span className={`inline-block rounded px-1.5 py-0.5 text-[10px] font-semibold ${toneBadgeClass(nameTone)}`}>
              {Math.round(nameRatio)}% match
            </span>
          )}
        </div>
      </div>
      <div className="grid grid-cols-12 gap-2 px-4 py-2.5">
        <span className="col-span-3 font-medium">Employer / issuer</span>
        <span className="col-span-4">{statedEmployer || "—"}</span>
        <span className="col-span-5 font-medium">
          {String(extracted.employer_or_issuer || "Not detected")}
        </span>
      </div>
      <div className="grid grid-cols-12 gap-2 px-4 py-2.5">
        <span className="col-span-3 font-medium">Monthly income</span>
        <span className="col-span-4 tabular-nums">{formatPKR(statedIncome)}</span>
        <span className="col-span-5 font-medium tabular-nums">{extractedIncome}</span>
      </div>
      <div className="grid grid-cols-12 gap-2 px-4 py-2.5">
        <span className="col-span-3 font-medium">Document type</span>
        <span className="col-span-4">Supporting proof</span>
        <span className="col-span-5 font-medium">
          {[extracted.document_kind, extracted.statement_period]
            .filter(Boolean)
            .join(" — ") || "—"}
        </span>
      </div>
    </div>
  );
}

function toneRowClass(tone: "match" | "warn" | "mismatch" | "neutral"): string {
  switch (tone) {
    case "match":
      return "bg-[#EDF4F0]/55";
    case "warn":
      return "bg-[#FFFBEB]/80";
    case "mismatch":
      return "bg-[#FEF2F2]/80";
    default:
      return "bg-white";
  }
}

function toneBadgeClass(tone: "match" | "warn" | "mismatch" | "neutral"): string {
  switch (tone) {
    case "match":
      return "bg-[#0F3D2E] text-white";
    case "warn":
      return "bg-[#B45309] text-white";
    case "mismatch":
      return "bg-[#991B1B] text-white";
    default:
      return "bg-[#EEF2EF] text-[#4C5E56]";
  }
}

function DocMiniDot({ status }: { status?: string }) {
  const color =
    status === "verified"
      ? "bg-[#0F3D2E]"
      : status === "flagged"
        ? "bg-[#B45309]"
        : status === "rejected"
          ? "bg-[#991B1B]"
          : "bg-[#CBD6CF]";
  return <span className={`h-2 w-2 rounded-full ${color}`} aria-hidden="true" />;
}

function VerdictBadge({
  status,
  expired,
}: {
  status: TenantVerification["status"];
  expired: boolean;
}) {
  if (status === "verified") {
    return (
      <span className="inline-flex items-center gap-1 rounded border border-[#0F3D2E]/25 bg-[#EDF4F0] px-2 py-0.5 text-[11px] font-medium text-[#0F3D2E]">
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        Verified
      </span>
    );
  }
  if (status === "flagged") {
    return (
      <span className="inline-flex items-center gap-1 rounded border border-[#B45309]/35 bg-[#FFFBEB] px-2 py-0.5 text-[11px] font-medium text-[#92400E]">
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        Visual check needed
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded border border-[#991B1B]/30 bg-[#FEF2F2] px-2 py-0.5 text-[11px] font-medium text-[#991B1B]">
      <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
      {expired ? "Expired CNIC" : getVerificationStatusLabel(status)}
    </span>
  );
}
