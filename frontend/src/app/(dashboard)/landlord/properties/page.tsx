"use client";

/**
 * Rentillect — Landlord Property Inventory (Phase 2 / Module 2)
 *
 * Displays all properties owned by the signed-in landlord across active,
 * occupied, draft, and delisted states with server-tagged Pakistani
 * jurisdiction badges, quick edit/view links, and occupied-safe delisting.
 */

import { useMemo, useState } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, ExternalLink, Loader2, Pencil, Plus, Trash2 } from "lucide-react";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import { delistProperty, fetchMyProperties, formatPKR } from "@/lib/api";
import { optimizeCloudinaryUrl } from "@/lib/cloudinary";
import {
  formatAreaSize,
  getOccupancyLabel,
  getPropertyTypeLabel,
  PROPERTY_STATUS_META,
} from "@/lib/propertyMeta";
import { getRequiredAccessToken, queryKeys } from "@/lib/queries";
import type { PropertyStatus, PropertySummary } from "@/types";

const STATUS_TABS: { value: "all" | PropertyStatus; label: string }[] = [
  { value: "all", label: "All" },
  { value: "active", label: "Active" },
  { value: "occupied", label: "Occupied" },
  { value: "draft", label: "Draft" },
  { value: "delisted", label: "Delisted" },
];

export default function LandlordPropertiesPage() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState<"all" | PropertyStatus>("all");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [mutationError, setMutationError] = useState<string | null>(null);

  const {
    data: properties = [],
    isLoading: loading,
    error: queryError,
  } = useQuery({
    queryKey: queryKeys.myProperties,
    queryFn: async () => {
      const token = await getRequiredAccessToken("Sign in again to view your properties.");
      return fetchMyProperties(token);
    },
  });

  const error =
    mutationError ??
    (queryError instanceof Error ? queryError.message : null);

  const filtered = useMemo(
    () =>
      statusFilter === "all"
        ? properties
        : properties.filter((p) => p.status === statusFilter),
    [properties, statusFilter]
  );

  async function handleDelist(prop: PropertySummary) {
    if (prop.status === "occupied") return;
    setMutationError(null);
    setBusyId(prop.id);
    try {
      const token = await getRequiredAccessToken("Sign in again to delist this property.");
      const updated = await delistProperty(token, prop.id);
      queryClient.setQueryData<PropertySummary[]>(
        queryKeys.myProperties,
        (prev) => (prev ?? []).map((p) => (p.id === prop.id ? updated : p))
      );
    } catch (err) {
      setMutationError(
        err instanceof Error ? err.message : "Could not delist property."
      );
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1">
          <h1 className="font-heading text-2xl sm:text-[1.75rem] font-semibold text-foreground">
            Your properties
          </h1>
          <p className="text-sm text-muted-foreground">
            Manage your listings, check the local rent law, and keep rent terms up to date.
          </p>
        </div>

        <Link
          href="/landlord/properties/new"
          className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2.5 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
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
                  ? "border-primary bg-primary text-white"
                  : "border-border bg-card text-muted-foreground hover:bg-background"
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
          className="rounded-lg border border-transparent bg-[var(--destructive-soft)] px-4 py-3 text-sm text-[var(--destructive-ink)]"
        >
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex items-center gap-2.5 py-12 text-sm text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin text-primary" />
          <span>Loading your property inventory...</span>
        </div>
      ) : filtered.length === 0 ? (
        <section className="rounded-xl border border-border bg-card shadow-xs p-10 text-center space-y-3">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-md bg-[var(--primary-soft)] text-primary">
            <Building2 className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="font-heading text-base font-semibold text-foreground">
            {properties.length === 0
              ? "List your first Pakistani property"
              : "No listings in this status"}
          </h2>
          <p className="mx-auto max-w-md text-sm text-muted-foreground">
            {properties.length === 0
              ? "Add your portion, house, or flat with its sector or Cantt area to automatically match the local rent law and publish it on the map."
              : "Switch status tabs or add a new property listing."}
          </p>
          {properties.length === 0 && (
            <div className="pt-1">
              <Link
                href="/landlord/properties/new"
                className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                Add property
              </Link>
            </div>
          )}
        </section>
      ) : (
        <div className="divide-y divide-border overflow-hidden rounded-lg border border-border bg-card">
          {filtered.map((prop) => {
            const statusMeta = PROPERTY_STATUS_META[prop.status];
            const isOccupied = prop.status === "occupied";
            const isDelisted = prop.status === "delisted";

            return (
              <article
                key={prop.id}
                className="flex flex-col gap-4 p-4 sm:flex-row sm:items-center sm:p-5"
              >
                <div className="h-28 w-full shrink-0 overflow-hidden rounded-md bg-muted sm:h-24 sm:w-36">
                  {prop.cover_image_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={optimizeCloudinaryUrl(prop.cover_image_url, {
                        width: 400,
                        height: 260,
                        crop: "fill",
                      })}
                      alt={prop.title}
                      loading="lazy"
                      decoding="async"
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-full w-full items-center justify-center text-muted-foreground">
                      <Building2 className="h-6 w-6" aria-hidden="true" />
                    </div>
                  )}
                </div>

                <div className="min-w-0 flex-1 space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`inline-flex rounded-full border px-2 py-0.5 text-xs font-medium ${statusMeta.badgeClass}`}
                    >
                      {statusMeta.label}
                    </span>
                    <JurisdictionSeal jurisdiction={prop.jurisdiction} />
                  </div>

                  <div>
                    <h2 className="truncate font-heading text-base font-semibold text-foreground">
                      {prop.title}
                    </h2>
                    <p className="text-xs text-muted-foreground">
                      {prop.area_name}, {prop.city_name}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                    <span className="font-heading text-sm font-semibold tabular-nums text-primary">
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
                      className="inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium text-foreground hover:bg-muted"
                    >
                      <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      View
                    </Link>
                    <Link
                      href={`/landlord/properties/${prop.id}/edit`}
                      className="inline-flex items-center gap-1.5 rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium text-foreground hover:bg-muted"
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
                      className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium text-[var(--destructive-ink)] hover:bg-[var(--destructive-soft)] disabled:cursor-not-allowed disabled:text-muted-foreground disabled:hover:bg-transparent"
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
