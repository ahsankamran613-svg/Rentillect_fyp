"use client";

/**
 * Rentillect — Escalate to Admin Mediation Modal (Phase 7 / Module 9)
 *
 * Allows a Landlord or Tenant inside a tenancy chat thread to open an official
 * `disputes` ticket with automatic compilation and attachment of the Chronological
 * Tenancy & Dispute Evidence PDF dossier.
 */

import { useState } from "react";
import { AlertCircle, Loader2, Scale, X } from "lucide-react";

import { DISPUTE_CATEGORY_META } from "@/lib/phase7Meta";
import type { ChatRoom, Dispute, DisputeCategory } from "@/types";

interface EscalateDisputeModalProps {
  room: ChatRoom;
  onClose: () => void;
  onSubmit: (payload: {
    category: DisputeCategory;
    description: string;
    attach_evidence_pdf: boolean;
  }) => Promise<Dispute>;
}

const CATEGORIES: DisputeCategory[] = [
  "security_deposit",
  "rent_payment",
  "maintenance_liability",
  "illegal_eviction_or_utility_cut",
  "fraudulent_listing_or_id",
  "other",
];

export function EscalateDisputeModal({
  room,
  onClose,
  onSubmit,
}: EscalateDisputeModalProps) {
  const [category, setCategory] = useState<DisputeCategory>("security_deposit");
  const [description, setDescription] = useState("");
  const [attachEvidence, setAttachEvidence] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const clean = description.trim();
    if (clean.length < 15) {
      setError("Describe the dispute clearly in at least 15 characters.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onSubmit({
        category,
        description: clean,
        attach_evidence_pdf: attachEvidence,
      });
      onClose();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not escalate dispute."
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className="!mt-0 fixed inset-0 z-50 flex items-center justify-center bg-[#13201B]/45 p-4 sm:p-6 overflow-y-auto"
      role="dialog"
      aria-modal="true"
      aria-labelledby="escalate-dispute-title"
    >
      <div className="mx-auto w-full max-w-lg rounded-lg border border-[#D5DED8] bg-white shadow-lg overflow-hidden">
        <div className="flex items-center justify-between border-b border-[#E6ECE8] px-5 py-4">
          <div className="flex items-center gap-2.5">
            <Scale className="h-4 w-4 text-[#B45309]" aria-hidden="true" />
            <div>
              <h2
                id="escalate-dispute-title"
                className="font-heading text-base font-semibold text-[#13201B]"
              >
                Request Help / Mediation
              </h2>
              <p className="text-xs text-[#4C5E56]">
                {room.property_title || "Tenancy chat"} with{" "}
                {room.counterparty.full_name}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close help dialog"
            className="rounded-md p-1.5 text-[#4C5E56] hover:bg-[#F7F8F6] hover:text-[#13201B]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          <div className="space-y-1.5">
            <label
              htmlFor="dispute-category"
              className="block text-xs font-semibold text-[#13201B]"
            >
              Issue category
            </label>
            <select
              id="dispute-category"
              value={category}
              onChange={(e) => setCategory(e.target.value as DisputeCategory)}
              className="w-full rounded-md border border-[#CBD6CF] bg-white px-3 py-2 text-sm text-[#13201B] focus:border-[#0F3D2E] focus:outline-none"
            >
              {CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {DISPUTE_CATEGORY_META[cat].label}
                </option>
              ))}
            </select>
            <p className="text-xs text-[#4C5E56]">
              {DISPUTE_CATEGORY_META[category].summary}
            </p>
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="dispute-description"
              className="block text-xs font-semibold text-[#13201B]"
            >
              Explain the issue
            </label>
            <textarea
              id="dispute-description"
              rows={4}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Explain the amount, agreement term, or date in dispute so our mediation team can check your record."
              className="w-full rounded-md border border-[#CBD6CF] bg-white px-3 py-2 text-sm text-[#13201B] leading-relaxed focus:border-[#0F3D2E] focus:outline-none"
            />
          </div>

          <label className="flex items-start gap-2.5 rounded-md border border-[#D5DED8] bg-[#F7F8F6] px-3.5 py-3 text-xs text-[#13201B] cursor-pointer">
            <input
              type="checkbox"
              checked={attachEvidence}
              onChange={(e) => setAttachEvidence(e.target.checked)}
              className="mt-0.5 h-3.5 w-3.5 accent-[#0F3D2E]"
            />
            <span>
              <strong className="font-semibold">
                Attach full rent, repair &amp; chat record (PDF)
              </strong>
              <span className="block text-[#4C5E56] mt-0.5">
                Includes agreement terms, legal checklist status, rent payment
                history, repair tickets, and chat messages.
              </span>
            </span>
          </label>

          {error && (
            <div className="flex items-start gap-2 rounded-md border border-[#B91C1C]/30 bg-[#FEF2F2] px-3 py-2 text-xs text-[#991B1B]">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <div className="flex items-center justify-end gap-2.5 pt-2 border-t border-[#EEF2EF]">
            <button
              type="button"
              onClick={onClose}
              className="rounded-md border border-[#CBD6CF] bg-white px-3.5 py-2 text-xs font-medium text-[#13201B] hover:bg-[#F7F8F6]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={busy}
              className="inline-flex items-center gap-2 rounded-md bg-[#B45309] px-4 py-2 text-xs font-medium text-white hover:bg-[#92400E] disabled:opacity-60"
            >
              {busy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              Submit mediation request
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
