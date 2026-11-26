"use client";

/**
 * Rentillect — Discovery Listing Card (Phase 2 / Module 2)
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
      className={`group overflow-hidden rounded-lg border bg-white transition-colors ${
        isSelected
          ? "border-[#0F3D2E] ring-1 ring-[#0F3D2E]"
          : "border-[#D5DED8] hover:border-[#9eb3a8]"
      }`}
    >
      <div className="flex flex-col sm:flex-row">
        <div className="relative aspect-[16/10] w-full shrink-0 overflow-hidden bg-[#eef2ef] sm:aspect-auto sm:w-48">
          {property.cover_image_url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={property.cover_image_url}
              alt={property.title}
              className="h-full w-full object-cover"
            />
          ) : (
            <div className="flex h-full min-h-[140px] w-full items-center justify-center text-[#7a8f85]">
              <Building2 className="h-6 w-6" aria-hidden="true" />
            </div>
          )}
          <span className="absolute left-2.5 top-2.5 rounded bg-white/95 px-2 py-0.5 text-[11px] font-medium text-[#13201B] border border-[#D5DED8]">
            {getPropertyTypeLabel(property.property_type)}
          </span>
        </div>

        <div className="flex min-w-0 flex-1 flex-col justify-between p-4 space-y-3">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <p className="font-heading text-lg font-semibold tabular-nums text-[#0F3D2E]">
                {formatPKR(property.rent_amount)}
                <span className="text-xs font-normal text-[#4C5E56]"> / month</span>
              </p>
              <JurisdictionSeal jurisdiction={property.jurisdiction} />
            </div>

            <Link
              href={`/properties/${property.id}`}
              onClick={(e) => e.stopPropagation()}
              className="block font-heading text-base font-semibold text-[#13201B] hover:text-[#0F3D2E] line-clamp-1"
            >
              {property.title}
            </Link>

            <p className="flex items-center gap-1.5 text-xs text-[#4C5E56]">
              <MapPin className="h-3.5 w-3.5 shrink-0 text-[#6c8177]" aria-hidden="true" />
              <span className="truncate">
                {property.area_name}, {property.city_name}
              </span>
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 border-t border-[#E6ECE8] pt-2.5 text-xs text-[#4C5E56]">
            <span className="font-medium text-[#13201B]">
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
