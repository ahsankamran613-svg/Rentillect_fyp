"use client";

/**
 * Rentillect — Tenant Maintenance Intake Form (Phase 6 / Module 8)
 *
 * Allows tenants to report maintenance issues in English or Roman Urdu with up
 * to 4 repair photos, invoking the Autonomous Maintenance Agent (lease clause
 * lookup + Pakistani statute retrieval + forced-JSON triage + sector technician
 * matching).
 */

import { useState } from "react";
import { AlertCircle, Camera, Loader2, Send, X } from "lucide-react";

import { MAINTENANCE_COMPLAINT_EXAMPLES } from "@/lib/phase6Meta";

interface TicketIntakeFormProps {
  areaLabel: string;
  statuteLabel: string;
  onSubmit: (payload: { description: string; photos: File[] }) => Promise<void>;
  onCancel: () => void;
}

export function TicketIntakeForm({
  areaLabel,
  statuteLabel,
  onSubmit,
  onCancel,
}: TicketIntakeFormProps) {
  const [description, setDescription] = useState("");
  const [photos, setPhotos] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const clean = description.trim();
    if (clean.length < 8) {
      setError("Describe the repair issue in at least 8 characters.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onSubmit({ description: clean, photos });
      setDescription("");
      setPhotos([]);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Maintenance triage could not complete."
      );
    } finally {
      setBusy(false);
    }
  }

  function handleFilePick(files: FileList | null) {
    if (!files) return;
    setPhotos(Array.from(files).slice(0, 4));
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-lg border border-primary/35 bg-white p-5 space-y-4"
    >
      <div className="flex items-start justify-between gap-3 border-b border-[var(--divider)] pb-3">
        <div>
          <h3 className="font-heading text-sm font-semibold text-foreground">
            Report a maintenance or repair issue
          </h3>
          <p className="text-xs text-muted-foreground">
            Write in English or Roman Urdu. Rentillect will check your lease
            clauses and {statuteLabel}, then match verified technicians in{" "}
            {areaLabel}.
          </p>
        </div>
        <button
          type="button"
          onClick={onCancel}
          aria-label="Close repair form"
          className="text-muted-foreground hover:text-foreground"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] p-3 text-xs text-[var(--destructive-ink)]">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {/* Bilingual Quick-Fill Examples */}
      <div className="space-y-1.5">
        <p className="text-[11px] font-medium text-muted-foreground">
          Quick examples
        </p>
        <div className="flex flex-wrap gap-1.5">
          {MAINTENANCE_COMPLAINT_EXAMPLES.map((ex) => (
            <button
              key={ex.label}
              type="button"
              onClick={() => setDescription(ex.text)}
              className="rounded border border-border bg-background px-2.5 py-1 text-[11px] text-foreground hover:border-primary hover:bg-[var(--primary-soft)]"
            >
              {ex.label} ({ex.language})
            </button>
          ))}
        </div>
      </div>

      <div className="space-y-1">
        <label
          htmlFor="repair-description"
          className="block text-xs font-medium text-foreground"
        >
          What needs repair?
        </label>
        <textarea
          id="repair-description"
          rows={3}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="e.g. Master bedroom ki ceiling se pani tapak raha hai barish ke baad..."
          className="w-full rounded-md border border-input bg-white px-3 py-2 text-xs text-foreground focus:border-primary focus:outline-none"
        />
      </div>

      <div className="space-y-1.5">
        <label
          htmlFor="repair-photos"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-foreground"
        >
          <Camera className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
          <span>Repair photos (optional, up to 4 images; 4 MB combined max)</span>
        </label>
        <input
          id="repair-photos"
          type="file"
          multiple
          accept=".png,.jpg,.jpeg,.webp"
          onChange={(e) => handleFilePick(e.target.files)}
          className="w-full rounded-md border border-input bg-background px-2.5 py-2 text-xs text-muted-foreground file:mr-2.5 file:rounded file:border-0 file:bg-primary file:px-2.5 file:py-1 file:text-xs file:font-medium file:text-white"
        />
        {photos.length > 0 && (
          <p className="text-[11px] text-muted-foreground">
            Selected: {photos.map((f) => f.name).join(", ")}
          </p>
        )}
      </div>

      <div className="flex items-center justify-end gap-2">
        <button
          type="button"
          onClick={onCancel}
          className="rounded-md border border-input px-3.5 py-2 text-xs font-medium text-muted-foreground"
        >
          Cancel
        </button>
        <button
          type="submit"
          disabled={busy}
          className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] disabled:opacity-60"
        >
          {busy ? (
            <>
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              Checking agreement, rent law &amp; local technicians...
            </>
          ) : (
            <>
              <Send className="h-3.5 w-3.5" aria-hidden="true" />
              Check responsibility &amp; send to landlord
            </>
          )}
        </button>
      </div>
    </form>
  );
}
