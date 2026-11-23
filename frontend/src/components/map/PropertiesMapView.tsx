"use client";

/**
 * Rentillect — MapLibre GL Discovery Atlas (Phase 2 / Module 2)
 *
 * Displays active Pakistani properties as interactive PKR price pins
 * (e.g., "PKR 115k") synchronized with the discovery ledger list. Clicking a
 * pin selects the listing and opens a crisp Pure Deed preview card with
 * direct navigation to `/properties/[id]`.
 */

import { useEffect, useMemo, useRef } from "react";
import Link from "next/link";
import {
  LngLatBounds,
  MAP_STYLE_URL,
  MapLibreMap,
  Marker,
  NavigationControl,
} from "@/lib/maplibre";
import { MapPin, X } from "lucide-react";

import { formatPKR } from "@/lib/api";
import {
  formatAreaSize,
  formatCompactPKR,
  getPropertyTypeLabel,
} from "@/lib/propertyMeta";
import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import type { PropertySummary } from "@/types";

const DEFAULT_CENTER: [number, number] = [73.0479, 33.6844];

interface PropertiesMapViewProps {
  properties: PropertySummary[];
  activePropertyId: string | null;
  hoveredPropertyId: string | null;
  onSelectProperty: (id: string | null) => void;
}

export function PropertiesMapView({
  properties,
  activePropertyId,
  hoveredPropertyId,
  onSelectProperty,
}: PropertiesMapViewProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const markersRef = useRef<
    Map<string, { marker: Marker; el: HTMLButtonElement }>
  >(new Map());
  const onSelectRef = useRef(onSelectProperty);
  onSelectRef.current = onSelectProperty;

  const mappable = useMemo(
    () =>
      properties.filter(
        (p) =>
          typeof p.latitude === "number" &&
          typeof p.longitude === "number" &&
          Number.isFinite(p.latitude) &&
          Number.isFinite(p.longitude)
      ),
    [properties]
  );

  const selectedProperty = useMemo(
    () => mappable.find((p) => p.id === activePropertyId) ?? null,
    [mappable, activePropertyId]
  );

  // Initialize MapLibre GL once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = new MapLibreMap({
      container: containerRef.current,
      style: MAP_STYLE_URL,
      center: DEFAULT_CENTER,
      zoom: 10.5,
    });
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");
    mapRef.current = map;

    const markers = markersRef.current;
    return () => {
      markers.forEach(({ marker }) => marker.remove());
      markers.clear();
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Sync PKR price markers whenever the filtered property list updates
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    markersRef.current.forEach(({ marker }) => marker.remove());
    markersRef.current.clear();

    mappable.forEach((prop) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = formatCompactPKR(prop.rent_amount);
      btn.setAttribute("aria-label", `${prop.title}, ${formatPKR(prop.rent_amount)}`);
      btn.className =
        "cursor-pointer rounded-full border border-white/80 bg-[#0F3D2E] px-2.5 py-1 text-xs font-semibold tabular-nums text-white shadow-sm transition-transform focus:outline-none focus:ring-2 focus:ring-[#1F5C48]";

      btn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        onSelectRef.current(prop.id);
      });

      const marker = new Marker({ element: btn })
        .setLngLat([prop.longitude as number, prop.latitude as number])
        .addTo(map);

      markersRef.current.set(prop.id, { marker, el: btn });
    });

    if (mappable.length === 1) {
      map.flyTo({
        center: [mappable[0].longitude as number, mappable[0].latitude as number],
        zoom: 13.5,
        duration: 650,
      });
    } else if (mappable.length > 1) {
      const bounds = new LngLatBounds();
      mappable.forEach((p) =>
        bounds.extend([p.longitude as number, p.latitude as number])
      );
      map.fitBounds(bounds, { padding: 64, maxZoom: 13.5, duration: 700 });
    }
  }, [mappable]);

  // Highlight active / hovered marker and fly to selected property
  useEffect(() => {
    markersRef.current.forEach(({ el }, id) => {
      const isSelected = id === activePropertyId;
      const isHovered = id === hoveredPropertyId;

      if (isSelected) {
        el.style.backgroundColor = "#B45309";
        el.style.color = "#FFFFFF";
        el.style.transform = "scale(1.12)";
        el.style.zIndex = "30";
      } else if (isHovered) {
        el.style.backgroundColor = "#13201B";
        el.style.color = "#FFFFFF";
        el.style.transform = "scale(1.08)";
        el.style.zIndex = "20";
      } else {
        el.style.backgroundColor = "#0F3D2E";
        el.style.color = "#FFFFFF";
        el.style.transform = "scale(1)";
        el.style.zIndex = "10";
      }
    });

    if (selectedProperty && mapRef.current) {
      mapRef.current.easeTo({
        center: [selectedProperty.longitude as number, selectedProperty.latitude as number],
        duration: 450,
      });
    }
  }, [activePropertyId, hoveredPropertyId, selectedProperty]);

  return (
    <div className="relative h-full w-full min-h-[420px] overflow-hidden rounded-lg border border-[#D5DED8] bg-[#e9efeb]">
      <div
        ref={containerRef}
        className="h-full w-full"
        aria-label="Interactive MapLibre GL rental property map"
      />

      {mappable.length === 0 && (
        <div className="pointer-events-none absolute inset-x-4 top-4 rounded-md border border-[#D5DED8] bg-white/95 px-3.5 py-2.5 text-xs text-[#4C5E56]">
          No pinned listings match these filters yet. Adjust your city, budget, or utility filters to view markers.
        </div>
      )}

      {selectedProperty && (
        <div className="absolute inset-x-4 bottom-4 z-20 mx-auto max-w-md rounded-lg border border-[#D5DED8] bg-white shadow-lg overflow-hidden">
          <div className="flex gap-3.5 p-3.5">
            <div className="h-24 w-28 shrink-0 overflow-hidden rounded-md bg-[#eef2ef]">
              {selectedProperty.cover_image_url ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={selectedProperty.cover_image_url}
                  alt={selectedProperty.title}
                  className="h-full w-full object-cover"
                />
              ) : (
                <div className="flex h-full w-full items-center justify-center text-[#7a8f85]">
                  <MapPin className="h-5 w-5" aria-hidden="true" />
                </div>
              )}
            </div>

            <div className="min-w-0 flex-1 space-y-1.5">
              <div className="flex items-start justify-between gap-2">
                <p className="font-heading text-base font-semibold tabular-nums text-[#0F3D2E]">
                  {formatPKR(selectedProperty.rent_amount)}
                  <span className="text-xs font-normal text-[#4C5E56]"> / mo</span>
                </p>
                <button
                  type="button"
                  onClick={() => onSelectProperty(null)}
                  aria-label="Close property preview"
                  className="rounded p-0.5 text-[#4C5E56] hover:bg-[#eef2ef] hover:text-[#13201B]"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              <h3 className="truncate font-heading text-sm font-semibold text-[#13201B]">
                {selectedProperty.title}
              </h3>

              <p className="truncate text-xs text-[#4C5E56]">
                {selectedProperty.area_name}, {selectedProperty.city_name}
              </p>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                <div className="flex items-center gap-2 text-xs text-[#4C5E56]">
                  <span>{formatAreaSize(selectedProperty.area_size, selectedProperty.area_unit)}</span>
                  <span>{getPropertyTypeLabel(selectedProperty.property_type)}</span>
                </div>
                <JurisdictionSeal jurisdiction={selectedProperty.jurisdiction} />
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between border-t border-[#E6ECE8] bg-[#F7F8F6] px-3.5 py-2">
            <span className="text-xs text-[#4C5E56]">
              {selectedProperty.bedrooms} bed, {selectedProperty.bathrooms} bath
            </span>
            <Link
              href={`/properties/${selectedProperty.id}`}
              className="rounded-md bg-[#0F3D2E] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#1F5C48]"
            >
              View listing
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
