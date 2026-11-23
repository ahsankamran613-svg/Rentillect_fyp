"use client";

/**
 * Rentillect — Landlord Property Inventory (Phase 2 / Module 2)
 *
 * Displays all properties owned by the signed-in landlord across active,
 * occupied, draft, and delisted states with server-tagged Pakistani
 * jurisdiction badges, quick edit/view links, and occupied-safe delisting.
 */

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Building2, ExternalLink, Loader2, Pencil, Plus, Trash2 } from "lucide-react";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import { delistProperty, fetchMyProperties, formatPKR } from "@/lib/api";
import {
  formatAreaSize,
  getOccupancyLabel,
  getPropertyTypeLabel,
  PROPERTY_STATUS_META,
} from "@/lib/propertyMeta";
import { createClient } from "@/lib/supabase/client";
import type { PropertyStatus, PropertySummary } from "@/types";

const STATUS_TABS: { value: "all" | PropertyStatus; label: string }[] = [
  { value: "all", label: "All" },
  { value: "active", label: "Active" },
  { value: "occupied", label: "Occupied" },
  { value: "draft", label: "Draft" },
  { value: "delisted", label: "Delisted" },
];

export default function LandlordPropertiesPage() {
  const [properties, setProperties] = useState<PropertySummary[]>([]);
  const [statusFilter, setStatusFilter] = useState<"all" | PropertyStatus>("all");
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const {
          data: { session },
        } = await createClient().auth.getSession();
        if (!session) return;
        const rows = await fetchMyProperties(session.access_token);
        if (active) setProperties(rows);
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Could not load your properties."
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  const filtered = useMemo(
    () =>
      statusFilter === "all"
        ? properties
        : properties.filter((p) => p.status === statusFilter),
    [properties, statusFilter]
  );

  async function handleDelist(prop: PropertySummary) {
    if (prop.status === "occupied") return;
    setError(null);
    setBusyId(prop.id);
    try {
      const {
        data: { session },
      } = await createClient().auth.getSession();
      if (!session) throw new Error("Sign in again to delist this property.");
      const updated = await delistProperty(session.access_token, prop.id);
      setProperties((prev) => prev.map((p) => (p.id === prop.id ? updated : p)));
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
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D5DED8] pb-5">
        <div className="space-y-1">
          <h1 className="font-heading text-2xl font-semibold text-[#13201B]">
            Your properties
          </h1>
          <p className="text-sm text-[#4C5E56]">
            Manage listings, verify Pakistani legal jurisdictions, and keep rent terms current.
          </p>
        </div>

        <Link
          href="/landlord/properties/new"
          className="inline-flex items-center gap-2 rounded-md bg-[#0F3D2E] px-4 py-2.5 text-sm font-medium text-white hover:bg-[#1F5C48]"
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          Add property
        </Link>
      </header>

      <div className="flex flex-wrap items-center gap-1.5">
        {STATUS_TABS.map((tab) => {
          const count =
            tab.value === "all"
              ? properties.length
              : properties.filter((p) => p.status === tab.value).length;
          const active = statusFilter === tab.value;
          return (
            <button
              key={tab.value}
              type="button"
              onClick={() => setStatusFilter(tab.value)}
              className={`inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                active
                  ? "border-[#0F3D2E] bg-[#0F3D2E] text-white"
                  : "border-[#D5DED8] bg-white text-[#4C5E56] hover:bg-[#F7F8F6]"
              }`}
            >
              <span>{tab.label}</span>
              <span className="tabular-nums opacity-80">{count}</span>
            </button>
          );
        })}
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-[#dc2626]/30 bg-[#fef2f2] px-4 py-3 text-sm text-[#991b1b]"
        >
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex items-center gap-2.5 py-12 text-sm text-[#4C5E56]">
          <Loader2 className="h-4 w-4 animate-spin text-[#0F3D2E]" />
          <span>Loading your property inventory...</span>
        </div>
      ) : filtered.length === 0 ? (
        <section className="rounded-lg border border-[#D5DED8] bg-white p-10 text-center space-y-3">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-md bg-[#edf4f0] text-[#0F3D2E]">
            <Building2 className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="font-heading text-base font-semibold text-[#13201B]">
            {properties.length === 0
              ? "List your first Pakistani property"
              : "No listings in this status"}
          </h2>
          <p className="mx-auto max-w-md text-sm text-[#4C5E56]">
            {properties.length === 0
              ? "Add your portion, house, or flat with its city sector to automatically map the governing rent act and publish to the MapLibre discovery map."
              : "Switch status tabs or add a new property listing."}
          </p>
          {properties.length === 0 && (
            <div className="pt-1">
              <Link
                href="/landlord/properties/new"
                className="inline-flex items-center gap-2 rounded-md bg-[#0F3D2E] px-4 py-2 text-sm font-medium text-white hover:bg-[#1F5C48]"
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                Add property
              </Link>
            </div>
          )}
        </section>
      ) : (
        <div className="divide-y divide-[#D5DED8] overflow-hidden rounded-lg border border-[#D5DED8] bg-white">
          {filtered.map((prop) => {
            const statusMeta = PROPERTY_STATUS_META[prop.status];
            const isOccupied = prop.status === "occupied";
            const isDelisted = prop.status === "delisted";

            return (
              <article
                key={prop.id}
                className="flex flex-col gap-4 p-4 sm:flex-row sm:items-center sm:p-5"
              >
                <div className="h-28 w-full shrink-0 overflow-hidden rounded-md bg-[#eef2ef] sm:h-24 sm:w-36">
                  {prop.cover_image_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={prop.cover_image_url}
                      alt={prop.title}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-full w-full items-center justify-center text-[#7a8f85]">
                      <Building2 className="h-6 w-6" aria-hidden="true" />
                    </div>
                  )}
                </div>

                <div className="min-w-0 flex-1 space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`inline-flex rounded border px-2 py-0.5 text-xs font-medium ${statusMeta.badgeClass}`}
                    >
                      {statusMeta.label}
                    </span>
                    <JurisdictionSeal jurisdiction={prop.jurisdiction} />
                  </div>

                  <div>
                    <h2 className="truncate font-heading text-base font-semibold text-[#13201B]">
                      {prop.title}
                    </h2>
                    <p className="text-xs text-[#4C5E56]">
                      {prop.area_name}, {prop.city_name}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#4C5E56]">
                    <span className="font-heading text-sm font-semibold tabular-nums text-[#0F3D2E]">
                      {formatPKR(prop.rent_amount)} / month
                    </span>
                    <span>{getPropertyTypeLabel(prop.property_type)}</span>
                    <span>{formatAreaSize(prop.area_size, prop.area_unit)}</span>
                    <span>{getOccupancyLabel(prop.occupancy_preference)}</span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 sm:flex-col sm:items-end">
                  <div className="flex items-center gap-2">
                    <Link
                      href={`/properties/${prop.id}`}
                      className="inline-flex items-center gap-1.5 rounded-md border border-[#CBD6CF] bg-white px-3 py-1.5 text-xs font-medium text-[#13201B] hover:bg-[#F7F8F6]"
                    >
                      <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      View
                    </Link>
                    <Link
                      href={`/landlord/properties/${prop.id}/edit`}
                      className="inline-flex items-center gap-1.5 rounded-md border border-[#CBD6CF] bg-white px-3 py-1.5 text-xs font-medium text-[#13201B] hover:bg-[#F7F8F6]"
                    >
                      <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                      Edit
                    </Link>
                  </div>

                  {!isDelisted && (
                    <button
                      type="button"
                      disabled={isOccupied || busyId === prop.id}
                      onClick={() => handleDelist(prop)}
                      title={
                        isOccupied
                          ? "Occupied properties cannot be delisted while a lease is active."
                          : "Remove listing from public search"
                      }
                      className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium text-[#991b1b] hover:bg-[#fef2f2] disabled:cursor-not-allowed disabled:text-[#8ea098] disabled:hover:bg-transparent"
                    >
                      {busyId === prop.id ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                      ) : (
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                      {isOccupied ? "Locked (occupied)" : "Delist"}
                    </button>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
