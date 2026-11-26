"use client";

/**
 * Rentillect — Document Verification Uploader (Phase 3 / Module 4)
 *
 * Drag-and-drop uploader for NADRA Smart CNIC (front & back) and optional
 * income proof. Surfaces instant OpenCV Quality Gate rejection banners (blur,
 * flash glare, low resolution) before any Gemini Vision tokens are spent.
 */

import { useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Loader2,
  RefreshCw,
  ShieldAlert,
  UploadCloud,
} from "lucide-react";

import { ApiError, uploadVerificationDocument } from "@/lib/api";
import {
  getVerificationStatusLabel,
  VERIFICATION_DOC_META,
} from "@/lib/applicationMeta";
import { createClient } from "@/lib/supabase/client";
import type {
  TenantVerification,
  VerificationDocType,
  VerificationSummary,
} from "@/types";

const DOC_ORDER: VerificationDocType[] = [
  "cnic_front",
  "cnic_back",
  "income_proof",
];

interface QualityFailureState {
  message: string;
  issues: string[];
  blurScore?: number;
  glareScore?: number;
}

interface VerificationUploaderProps {
  applicationId: string;
  initialVerifications?: Array<VerificationSummary | TenantVerification>;
  disabled?: boolean;
  onVerificationComplete?: (verification: TenantVerification) => void;
}

export function VerificationUploader({
  applicationId,
  initialVerifications = [],
  disabled = false,
  onVerificationComplete,
}: VerificationUploaderProps) {
  const [records, setRecords] = useState<
    Partial<Record<VerificationDocType, VerificationSummary | TenantVerification>>
  >(() => {
    const map: Partial<
      Record<VerificationDocType, VerificationSummary | TenantVerification>
    > = {};
    for (const item of initialVerifications) {
      map[item.document_type] = item;
    }
    return map;
  });

  const [uploadingType, setUploadingType] =
    useState<VerificationDocType | null>(null);
  const [dragOverType, setDragOverType] = useState<VerificationDocType | null>(
    null
  );
  const [failures, setFailures] = useState<
    Partial<Record<VerificationDocType, QualityFailureState>>
  >({});

  const inputRefs = useRef<
    Partial<Record<VerificationDocType, HTMLInputElement | null>>
  >({});

  async function handleFileUpload(
    docType: VerificationDocType,
    file: File | undefined
  ) {
    if (!file || disabled) return;

    setFailures((prev) => {
      const next = { ...prev };
      delete next[docType];
      return next;
    });
    setUploadingType(docType);

    try {
      const {
        data: { session },
      } = await createClient().auth.getSession();
      if (!session?.access_token) {
        setFailures((prev) => ({
          ...prev,
          [docType]: {
            message: "Your session expired. Sign in again to upload documents.",
            issues: [],
          },
        }));
        return;
      }

      const result = await uploadVerificationDocument(
        session.access_token,
        applicationId,
        docType,
        file
      );
      setRecords((prev) => ({ ...prev, [docType]: result }));
      onVerificationComplete?.(result);
    } catch (err) {
      if (err instanceof ApiError) {
        setFailures((prev) => ({
          ...prev,
          [docType]: {
            message: err.message,
            issues: err.qualityIssues ?? [],
            blurScore: err.blurScore,
            glareScore: err.glareScore,
          },
        }));
      } else {
        setFailures((prev) => ({
          ...prev,
          [docType]: {
            message:
              err instanceof Error && err.message
                ? err.message
                : "Upload failed. Check your connection and try again.",
            issues: [],
          },
        }));
      }
    } finally {
      setUploadingType(null);
      const input = inputRefs.current[docType];
      if (input) input.value = "";
    }
  }

  return (
    <div className="space-y-3">
      <div className="divide-y divide-[#E6ECE8] rounded-lg border border-[#D5DED8] bg-white overflow-hidden">
        {DOC_ORDER.map((docType) => {
          const meta = VERIFICATION_DOC_META[docType];
          const record = records[docType];
          const failure = failures[docType];
          const isUploading = uploadingType === docType;
          const isDragOver = dragOverType === docType;

          return (
            <div key={docType} className="p-4 sm:p-5 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-0.5 max-w-[54ch]">
                  <div className="flex flex-wrap items-center gap-2">
                    <h4 className="font-heading text-sm font-semibold text-[#13201B]">
                      {meta.title}
                    </h4>
                    {meta.requiredForCnic && (
                      <span className="rounded border border-[#D5DED8] bg-[#F7F8F6] px-1.5 py-0.5 text-[11px] font-medium text-[#4C5E56]">
                        Required for CNIC check
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-[#4C5E56]">{meta.subtitle}</p>
                </div>

                <StatusStamp record={record} />
              </div>

              {/* OpenCV Quality Gate Rejection Banner */}
              {failure && (
                <div
                  role="alert"
                  className="rounded-md border border-[#991B1B]/30 bg-[#FEF2F2] px-3.5 py-3 text-xs text-[#991B1B] space-y-1.5"
                >
                  <div className="flex items-start gap-2 font-medium">
                    <ShieldAlert
                      className="h-4 w-4 shrink-0 mt-0.5"
                      aria-hidden="true"
                    />
                    <span>{failure.message}</span>
                  </div>
                  {failure.issues.length > 1 && (
                    <ul className="list-disc pl-6 space-y-0.5 text-[#7F1D1D]">
                      {failure.issues.slice(1).map((issue) => (
                        <li key={issue}>{issue}</li>
                      ))}
                    </ul>
                  )}
                  {(failure.blurScore !== undefined ||
                    failure.glareScore !== undefined) && (
                    <p className="pl-6 text-[11px] tabular-nums text-[#7F1D1D]/90">
                      Quality check stopped before AI scan
                      {failure.blurScore !== undefined
                        ? ` — Sharpness ${failure.blurScore.toFixed(0)} (min 80)`
                        : ""}
                      {failure.glareScore !== undefined
                        ? `, Glare ${(failure.glareScore * 100).toFixed(1)}% (max 8%)`
                        : ""}
                      . Retake in steady indirect lighting.
                    </p>
                  )}
                </div>
              )}

              {/* Cross-Reference Feedback when Flagged or Rejected */}
              {record &&
                (record.status === "flagged" ||
                  record.status === "rejected" ||
                  record.is_cnic_expired) && (
                  <div
                    className={`rounded-md border px-3.5 py-2.5 text-xs ${
                      record.status === "rejected" || record.is_cnic_expired
                        ? "border-[#991B1B]/30 bg-[#FEF2F2] text-[#991B1B]"
                        : "border-[#B45309]/35 bg-[#FFFBEB] text-[#92400E]"
                    }`}
                  >
                    <p className="font-medium">
                      {record.is_cnic_expired
                        ? "CNIC card has expired. Upload a renewed NADRA Smart CNIC."
                        : record.cross_ref_scores?.reason ||
                          "Document needs re-upload or landlord visual confirmation."}
                    </p>
                    {record.review_notes && (
                      <p className="mt-1 text-[11px] opacity-90">
                        Landlord note: {record.review_notes}
                      </p>
                    )}
                  </div>
                )}

              {/* Verified Extraction Summary */}
              {record && record.status === "verified" && (
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#0F3D2E]/20 bg-[#EDF4F0] px-3.5 py-2 text-xs text-[#0F3D2E]">
                  <span className="flex items-center gap-2 font-medium">
                    <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>
                      {record.cross_ref_scores?.reason ||
                        "Verified against your profile record."}
                    </span>
                  </span>
                  {typeof record.cross_ref_scores?.name_ratio === "number" && (
                    <span className="tabular-nums text-[11px] font-medium">
                      Name match {Math.round(record.cross_ref_scores.name_ratio)}%
                    </span>
                  )}
                </div>
              )}

              {/* Drag-and-Drop Capture Zone */}
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  if (!disabled && !isUploading) setDragOverType(docType);
                }}
                onDragLeave={() => setDragOverType(null)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragOverType(null);
                  const dropped = e.dataTransfer.files?.[0];
                  void handleFileUpload(docType, dropped);
                }}
                className={`flex flex-wrap items-center justify-between gap-3 rounded-md border border-dashed px-4 py-3 transition-colors ${
                  isDragOver
                    ? "border-[#0F3D2E] bg-[#EDF4F0]"
                    : "border-[#CBD6CF] bg-[#F7F8F6]"
                } ${disabled ? "opacity-60" : ""}`}
              >
                <div className="flex items-center gap-2.5 text-xs text-[#4C5E56]">
                  {isUploading ? (
                    <Loader2 className="h-4 w-4 animate-spin text-[#0F3D2E] shrink-0" />
                  ) : (
                    <UploadCloud
                      className="h-4 w-4 text-[#0F3D2E] shrink-0"
                      aria-hidden="true"
                    />
                  )}
                  <span>
                    {isUploading
                      ? "Checking image sharpness, glare, and reading fields..."
                      : meta.tips}
                  </span>
                </div>

                <div>
                  <input
                    ref={(el) => {
                      inputRefs.current[docType] = el;
                    }}
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    disabled={disabled || isUploading}
                    className="sr-only"
                    id={`upload-${applicationId}-${docType}`}
                    onChange={(e) =>
                      void handleFileUpload(docType, e.target.files?.[0])
                    }
                  />
                  <label
                    htmlFor={`upload-${applicationId}-${docType}`}
                    className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium cursor-pointer transition-colors ${
                      disabled || isUploading
                        ? "pointer-events-none bg-[#D5DED8] text-[#4C5E56]"
                        : record
                          ? "border border-[#CBD6CF] bg-white text-[#13201B] hover:bg-[#EEF2EF]"
                          : "bg-[#0F3D2E] text-white hover:bg-[#1F5C48]"
                    }`}
                  >
                    {record ? (
                      <>
                        <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                        Replace photo
                      </>
                    ) : (
                      "Upload photo"
                    )}
                  </label>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      <p className="text-[11px] text-[#4C5E56]">
        Stored in private encrypted storage and accessible only via 5-minute
        signed links to you and the property owner.
      </p>
    </div>
  );
}

function StatusStamp({
  record,
}: {
  record?: VerificationSummary | TenantVerification;
}) {
  if (!record) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded border border-[#D5DED8] bg-[#F7F8F6] px-2 py-0.5 text-xs font-medium text-[#4C5E56]">
        <Clock className="h-3.5 w-3.5" aria-hidden="true" />
        Not uploaded
      </span>
    );
  }

  if (record.status === "verified") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded border border-[#0F3D2E]/25 bg-[#EDF4F0] px-2 py-0.5 text-xs font-medium text-[#0F3D2E]">
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        {getVerificationStatusLabel(record.status)}
      </span>
    );
  }

  if (record.status === "flagged") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded border border-[#B45309]/35 bg-[#FFFBEB] px-2 py-0.5 text-xs font-medium text-[#92400E]">
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        {getVerificationStatusLabel(record.status)}
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-1.5 rounded border border-[#991B1B]/30 bg-[#FEF2F2] px-2 py-0.5 text-xs font-medium text-[#991B1B]">
      <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
      {record.is_cnic_expired
        ? "Expired CNIC"
        : getVerificationStatusLabel(record.status)}
    </span>
  );
}
