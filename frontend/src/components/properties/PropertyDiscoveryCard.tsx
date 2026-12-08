"use client";

/**
 * Rentillect — Discovery Listing Card (Civic Navy & Multani Cobalt)
 *
 * Hairline-bordered architectural property card synced with the MapLibre GL
 * discovery atlas. Surfaces monthly PKR rent, Pakistani size & meter status,
 * occupancy preference, and auto-tagged legal jurisdiction.
 */

import { memo } from "react";
import Link from "next/link";
import { BedDouble, Building2, Flame, MapPin, Zap } from "lucide-react";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import { formatPKR } from "@/lib/api";
import { optimizeCloudinaryUrl } from "@/lib/cloudinary";
import {
  formatAreaSize,
  getMeterLabel,
  getOccupancyLabel,
  getPropertyTypeLabel,
} from "@/lib/propertyMeta";
import type { PropertySummary } from "@/types";

interface PropertyDiscoveryCardProps {
  property: PropertySummary;
  isSelected?: boolean;
  onSelect?: (id: string) => void;
  onHoverStart?: (id: string) => void;
  onHoverEnd?: (id: string) => void;
}

export const PropertyDiscoveryCard = memo(function PropertyDiscoveryCard({
  property,
  isSelected = false,
  onSelect,
  onHoverStart,
  onHoverEnd,
}: PropertyDiscoveryCardProps) {
  return (
    <article
      onMouseEnter={onHoverStart ? () => onHoverStart(property.id) : undefined}
      onMouseLeave={onHoverEnd ? () => onHoverEnd(property.id) : undefined}
      onClick={onSelect ? () => onSelect(property.id) : undefined}
      className={`group overflow-hidden rounded-xl border bg-card transition-all ${
        isSelected
          ? "border-primary ring-1 ring-primary shadow-sm"
          : "border-border shadow-xs hover:border-primary/40 hover:shadow-sm"
      }`}
    >
      <div className="flex flex-col sm:flex-row">
        <div className="relative aspect-[16/10] w-full shrink-0 overflow-hidden bg-muted sm:aspect-auto sm:w-48">
          {property.cover_image_url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={optimizeCloudinaryUrl(property.cover_image_url, {
                width: 640,
                height: 400,
                crop: "fill",
              })}
              alt={property.title}
              loading="lazy"
              decoding="async"
              className="h-full w-full object-cover transition-transform duration-500 ease-out group-hover:scale-[1.04]"
            />
          ) : (
            <div className="flex h-full min-h-[140px] w-full items-center justify-center text-muted-foreground">
              <Building2 className="h-6 w-6" aria-hidden="true" />
            </div>
          )}
          <div
            className="pointer-events-none absolute inset-x-0 bottom-0 h-14 bg-gradient-to-t from-[#0F172A]/60 via-[#0F172A]/20 to-transparent"
            aria-hidden="true"
          />
          <span className="absolute left-2.5 top-2.5 rounded-md bg-card/95 px-2 py-0.5 text-[11px] font-medium text-foreground border border-border shadow-xs">
            {getPropertyTypeLabel(property.property_type)}
          </span>
          {(property.is_furnished ||
            (property.electricity_meter === "separate" &&
              property.gas_meter === "separate")) && (
            <span className="absolute bottom-2 left-2.5 rounded bg-[var(--navy)]/85 px-2 py-0.5 text-[11px] font-medium text-white backdrop-blur-xs">
              {property.is_furnished ? "Furnished" : "Separate Meters"}
            </span>
          )}
        </div>

        <div className="flex min-w-0 flex-1 flex-col justify-between p-4 space-y-3">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <p className="font-heading text-lg font-semibold tabular-nums text-foreground">
                {formatPKR(property.rent_amount)}
                <span className="text-xs font-normal text-muted-foreground"> / month</span>
              </p>
              <JurisdictionSeal jurisdiction={property.jurisdiction} />
            </div>

            <Link
              href={`/properties/${property.id}`}
              onClick={(e) => e.stopPropagation()}
              className="block font-heading text-base font-semibold text-foreground hover:text-primary line-clamp-1"
            >
              {property.title}
            </Link>

            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <MapPin className="h-3.5 w-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
              <span className="truncate">
                {property.area_name}, {property.city_name}
              </span>
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 border-t border-[var(--divider)] pt-2.5 text-xs text-muted-foreground">
            <span className="font-medium text-foreground">
              {formatAreaSize(property.area_size, property.area_unit)}
            </span>
            <span className="inline-flex items-center gap-1">
              <BedDouble className="h-3.5 w-3.5" aria-hidden="true" />
              {property.bedrooms} bed, {property.bathrooms} bath
            </span>
            <span className="inline-flex items-center gap-1">
              <Zap className="h-3.5 w-3.5" aria-hidden="true" />
              Elec: {getMeterLabel(property.electricity_meter)}
            </span>
            <span className="inline-flex items-center gap-1">
              <Flame className="h-3.5 w-3.5" aria-hidden="true" />
              Gas: {getMeterLabel(property.gas_meter)}
            </span>
            <span>{getOccupancyLabel(property.occupancy_preference)}</span>
          </div>
        </div>
      </div>
    </article>
  );
});
