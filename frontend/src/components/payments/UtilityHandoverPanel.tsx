"use client";

/**
 * Rentillect — Utility Meter Handover Folio (Phase 6 / Module 7)
 *
 * Paired Move-In vs Move-Out Electricity & Gas meter comparison sheet with
 * signed meter photo links, consumption delta strip, pending move-out utility
 * dues (synced into Security Settlement), and counter-party confirmation.
 */

import { useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  Flame,
  Loader2,
  Zap,
} from "lucide-react";

import { formatPKR } from "@/lib/api";
import type {
  HandoverType,
  LeaseHandoversResponse,
  UtilityHandover,
} from "@/types";

interface UtilityHandoverPanelProps {
  handovers: LeaseHandoversResponse;
  currentUserId: string;
  onRecordHandover: (payload: {
    handover_type: HandoverType;
    electricity_meter_reading?: number | null;
    gas_meter_reading?: number | null;
    pending_utility_dues?: number;
    property_condition_notes?: string;
    electricity_photo?: File | null;
    gas_photo?: File | null;
  }) => Promise<void>;
  onConfirmHandover: (handoverId: string) => Promise<void>;
}

export function UtilityHandoverPanel({
  handovers,
  currentUserId,
  onRecordHandover,
  onConfirmHandover,
}: UtilityHandoverPanelProps) {
  const [editingType, setEditingType] = useState<HandoverType | null>(null);
  const [elecReading, setElecReading] = useState("");
  const [gasReading, setGasReading] = useState("");
  const [pendingDues, setPendingDues] = useState("0");
  const [conditionNotes, setConditionNotes] = useState("");
  const [elecPhoto, setElecPhoto] = useState<File | null>(null);
  const [gasPhoto, setGasPhoto] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirmingId, setConfirmingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  function openEditor(type: HandoverType, existing: UtilityHandover | null) {
    setEditingType(type);
    setElecReading(
      existing?.electricity_meter_reading !== null &&
        existing?.electricity_meter_reading !== undefined
        ? String(existing.electricity_meter_reading)
        : ""
    );
    setGasReading(
      existing?.gas_meter_reading !== null &&
        existing?.gas_meter_reading !== undefined
        ? String(existing.gas_meter_reading)
        : ""
    );
    setPendingDues(String(existing?.pending_utility_dues ?? 0));
    setConditionNotes(existing?.property_condition_notes ?? "");
    setElecPhoto(null);
    setGasPhoto(null);
    setError(null);
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!editingType) return;
    const elecVal = elecReading.trim() ? Number(elecReading) : null;
    const gasVal = gasReading.trim() ? Number(gasReading) : null;
    if (elecVal === null && gasVal === null) {
      setError("Enter at least one electricity or gas meter reading.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onRecordHandover({
        handover_type: editingType,
        electricity_meter_reading: elecVal,
        gas_meter_reading: gasVal,
        pending_utility_dues: Number(pendingDues) || 0,
        property_condition_notes: conditionNotes.trim() || undefined,
        electricity_photo: elecPhoto,
        gas_photo: gasPhoto,
      });
      setEditingType(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not save meter readings."
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirm(id: string) {
    setConfirmingId(id);
    setError(null);
    try {
      await onConfirmHandover(id);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not confirm readings."
      );
    } finally {
      setConfirmingId(null);
    }
  }

  function renderCard(type: HandoverType, record: UtilityHandover | null) {
    const title = type === "move_in" ? "Move-in meter record" : "Move-out meter record";
    const canConfirm =
      record && !record.confirmed_by && record.recorded_by !== currentUserId;

    return (
      <section className="rounded-lg border border-border bg-card overflow-hidden flex flex-col">
        <div className="px-5 py-3.5 border-b border-[var(--divider)] flex items-center justify-between gap-2">
          <div>
            <h3 className="font-heading text-sm font-semibold text-foreground">
              {title}
            </h3>
            <p className="text-xs text-muted-foreground">
              {type === "move_in"
                ? "Move-in meter readings"
                : "Move-out meter readings & final bills"}
            </p>
          </div>
          <button
            type="button"
            onClick={() => openEditor(type, record)}
            className="rounded-md border border-input bg-card px-3 py-1.5 text-xs font-medium text-foreground hover:border-primary hover:text-primary"
          >
            {record ? "Update readings" : "Record readings"}
          </button>
        </div>

        <div className="p-5 flex-1 space-y-4">
          {record ? (
            <>
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-md border border-[var(--divider)] bg-background p-3.5 space-y-1.5">
                  <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                    <Zap className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                    <span>Electricity meter</span>
                  </div>
                  <p className="font-heading text-lg font-semibold tabular-nums text-foreground">
                    {record.electricity_meter_reading !== null
                      ? `${record.electricity_meter_reading.toLocaleString("en-PK")} kWh`
                      : "Not logged"}
                  </p>
                  {record.electricity_photo_url && (
                    <a
                      href={record.electricity_photo_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-[11px] font-medium text-primary hover:underline"
                    >
                      View meter photo
                      <ExternalLink className="h-3 w-3" aria-hidden="true" />
                    </a>
                  )}
                </div>

                <div className="rounded-md border border-[var(--divider)] bg-background p-3.5 space-y-1.5">
                  <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                    <Flame className="h-3.5 w-3.5 text-[var(--brass)]" aria-hidden="true" />
                    <span>Gas meter</span>
                  </div>
                  <p className="font-heading text-lg font-semibold tabular-nums text-foreground">
                    {record.gas_meter_reading !== null
                      ? `${record.gas_meter_reading.toLocaleString("en-PK")} HM3 (gas units)`
                      : "Not logged"}
                  </p>
                  {record.gas_photo_url && (
                    <a
                      href={record.gas_photo_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-[11px] font-medium text-primary hover:underline"
                    >
                      View meter photo
                      <ExternalLink className="h-3 w-3" aria-hidden="true" />
                    </a>
                  )}
                </div>
              </div>

              {type === "move_out" && (
                <div className="flex items-center justify-between rounded-md border border-[var(--divider)] px-3.5 py-2.5 text-xs">
                  <span className="text-muted-foreground">
                    Pending unpaid utility bills (syncs to settlement)
                  </span>
                  <span className="font-semibold tabular-nums text-foreground">
                    {formatPKR(record.pending_utility_dues)}
                  </span>
                </div>
              )}

              {record.property_condition_notes && (
                <p className="text-xs text-muted-foreground leading-relaxed">
                  <strong className="font-medium text-foreground">
                    Condition notes:
                  </strong>{" "}
                  {record.property_condition_notes}
                </p>
              )}

              <div className="border-t border-[var(--divider)] pt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
                <span className="text-muted-foreground">
                  Recorded by{" "}
                  <strong className="font-medium text-foreground">
                    {record.recorded_by_name || "Participant"}
                  </strong>
                </span>

                {record.confirmed_by ? (
                  <span className="inline-flex items-center gap-1 rounded border border-transparent bg-[var(--primary-soft)] px-2 py-0.5 text-[11px] font-medium text-primary">
                    <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                    Confirmed by {record.confirmed_by_name || "counter-party"}
                  </span>
                ) : canConfirm ? (
                  <button
                    type="button"
                    disabled={confirmingId === record.id}
                    onClick={() => void handleConfirm(record.id)}
                    className="inline-flex items-center gap-1.5 rounded-md bg-primary px-3 py-1.5 text-xs font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow disabled:opacity-60"
                  >
                    {confirmingId === record.id ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    Confirm meter readings
                  </button>
                ) : (
                  <span className="rounded border border-transparent bg-[var(--brass-soft)] px-2 py-0.5 text-[11px] font-medium text-[var(--brass-ink)]">
                    Awaiting counter-party confirmation
                  </span>
                )}
              </div>
            </>
          ) : (
            <p className="text-xs text-muted-foreground leading-relaxed">
              No {type === "move_in" ? "move-in" : "move-out"} readings logged
              yet. Record electricity and gas meter numbers with photos so both
              sides have confirmed meter readings.
            </p>
          )}
        </div>
      </section>
    );
  }

  return (
    <div className="space-y-5">
      {/* Consumption Delta Strip when both handovers exist */}
      {(handovers.electricity_units_consumed !== null ||
        handovers.gas_units_consumed !== null) && (
        <div className="grid gap-px rounded-lg border border-border bg-border overflow-hidden sm:grid-cols-2">
          <div className="bg-card px-5 py-3 flex items-center justify-between">
            <span className="text-xs text-muted-foreground">
              Total tenancy electricity consumption
            </span>
            <span className="font-heading text-sm font-semibold tabular-nums text-primary">
              {handovers.electricity_units_consumed !== null
                ? `${handovers.electricity_units_consumed.toLocaleString("en-PK")} kWh`
                : "N/A"}
            </span>
          </div>
          <div className="bg-card px-5 py-3 flex items-center justify-between">
            <span className="text-xs text-muted-foreground">
              Total tenancy gas consumption
            </span>
            <span className="font-heading text-sm font-semibold tabular-nums text-primary">
              {handovers.gas_units_consumed !== null
                ? `${handovers.gas_units_consumed.toLocaleString("en-PK")} HM3 (gas units)`
                : "N/A"}
            </span>
          </div>
        </div>
      )}

      {error && (
        <div className="flex items-start gap-2 rounded-md border border-transparent bg-[var(--destructive-soft)] px-4 py-3 text-xs text-[var(--destructive-ink)]">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-2">
        {renderCard("move_in", handovers.move_in)}
        {renderCard("move_out", handovers.move_out)}
      </div>

      {/* Inline Editor Drawer */}
      {editingType && (
        <form
          onSubmit={handleSave}
          className="rounded-lg border border-primary/35 bg-card p-5 space-y-4"
        >
          <div className="flex items-center justify-between border-b border-[var(--divider)] pb-3">
            <h4 className="font-heading text-sm font-semibold text-foreground">
              {editingType === "move_in"
                ? "Record move-in meter handover"
                : "Record move-out meter handover"}
            </h4>
            <button
              type="button"
              onClick={() => setEditingType(null)}
              className="text-xs text-muted-foreground hover:text-foreground"
            >
              Cancel
            </button>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1">
              <label className="block text-xs font-medium text-foreground">
                Electricity meter reading (kWh)
              </label>
              <input
                type="number"
                step="0.01"
                min="0"
                value={elecReading}
                onChange={(e) => setElecReading(e.target.value)}
                placeholder="e.g. 14200"
                className="w-full rounded-md border border-input px-3 py-2 text-xs tabular-nums text-foreground focus:border-primary focus:outline-none"
              />
              <input
                type="file"
                accept=".png,.jpg,.jpeg,.webp"
                onChange={(e) => setElecPhoto(e.target.files?.[0] ?? null)}
                className="w-full text-[11px] text-muted-foreground"
              />
            </div>

            <div className="space-y-1">
              <label className="block text-xs font-medium text-foreground">
                Gas meter reading (HM3 — gas units)
              </label>
              <input
                type="number"
                step="0.01"
                min="0"
                value={gasReading}
                onChange={(e) => setGasReading(e.target.value)}
                placeholder="e.g. 3850"
                className="w-full rounded-md border border-input px-3 py-2 text-xs tabular-nums text-foreground focus:border-primary focus:outline-none"
              />
              <input
                type="file"
                accept=".png,.jpg,.jpeg,.webp"
                onChange={(e) => setGasPhoto(e.target.files?.[0] ?? null)}
                className="w-full text-[11px] text-muted-foreground"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            {editingType === "move_out" && (
              <div className="space-y-1">
                <label className="block text-xs font-medium text-foreground">
                  Pending unpaid utility dues (PKR)
                </label>
                <input
                  type="number"
                  step="1"
                  min="0"
                  value={pendingDues}
                  onChange={(e) => setPendingDues(e.target.value)}
                  className="w-full rounded-md border border-input px-3 py-2 text-xs tabular-nums text-foreground focus:border-primary focus:outline-none"
                />
              </div>
            )}

            <div
              className={`space-y-1 ${editingType === "move_in" ? "sm:col-span-2" : ""}`}
            >
              <label className="block text-xs font-medium text-foreground">
                House &amp; fixtures condition notes
              </label>
              <input
                type="text"
                value={conditionNotes}
                onChange={(e) => setConditionNotes(e.target.value)}
                placeholder="e.g. Paint intact, 2 sets of keys handed over, all fans operational"
                className="w-full rounded-md border border-input px-3 py-2 text-xs text-foreground focus:border-primary focus:outline-none"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setEditingType(null)}
              className="rounded-md border border-input px-3.5 py-2 text-xs font-medium text-muted-foreground"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={busy}
              className="inline-flex items-center gap-1.5 rounded-md bg-primary px-4 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow disabled:opacity-60"
            >
              {busy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              Save meter handover
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
