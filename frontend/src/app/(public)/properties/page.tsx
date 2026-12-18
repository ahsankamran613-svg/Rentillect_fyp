"use client";

/**
 * Rentillect — Public Property Discovery & Split MapLibre Atlas (Phase 2 / Module 2)
 *
 * Filterable Pakistani residential rental explorer with synchronized MapLibre GL
 * PKR price markers, city/sector/jurisdiction filters, meter & occupancy filters,
 * and responsive Split / Grid / Map layout controls.
 */

import { useCallback, useEffect, useMemo, useState } from "react";
import dynamic from "next/dynamic";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Columns2, Landmark, LayoutGrid, Loader2, Map as MapIcon, RotateCcw, Scale, Search, X } from "lucide-react";

import { PropertyDiscoveryCard } from "@/components/properties/PropertyDiscoveryCard";
import { PublicHeader } from "@/components/shell/PublicHeader";
import {
  fetchAreasByCity,
  fetchCities,
  fetchPropertyMapPins,
  fetchPublicProperties,
} from "@/lib/api";
import {
  ELECTRICITY_METER_OPTIONS,
  FURNISHING_OPTIONS,
  JURISDICTION_META,
  OCCUPANCY_OPTIONS,
  PROPERTY_TYPE_OPTIONS,
} from "@/lib/propertyMeta";
import { queryKeys } from "@/lib/queries";
import type {
  ElectricityMeterType,
  FurnishingStatus,
  LegalJurisdiction,
  OccupancyPreference,
  PropertySearchFilters,
  PropertyType,
} from "@/types";

const PropertiesMapView = dynamic(
  () =>
    import("@/components/map/PropertiesMapView").then(
      (mod) => mod.PropertiesMapView
    ),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-full min-h-[380px] w-full items-center justify-center rounded-xl border border-transparent bg-muted/40 text-xs text-muted-foreground">
        <Loader2 className="mr-2 h-4 w-4 animate-spin text-primary" />
        Loading interactive map...
      </div>
    ),
  }
);

const SELECT_CLASS =
  "rounded-md border border-input bg-card px-2.5 py-2 text-xs font-medium text-foreground focus:border-primary focus:outline-none";

const LOCAL_JURISDICTIONS: LegalJurisdiction[] = [
  "islamabad",
  "punjab",
  "sindh",
  "kpk",
  "balochistan",
  "cantonment",
];

export default function PropertiesDiscoveryPage() {
  const [filters, setFilters] = useState<PropertySearchFilters>({
    page: 1,
    page_size: 12,
  });
  const [searchInput, setSearchInput] = useState("");
  const [minRentInput, setMinRentInput] = useState("");
  const [maxRentInput, setMaxRentInput] = useState("");

  useEffect(() => {
    const trimmed = searchInput.trim() || undefined;
    const timer = setTimeout(() => {
      setFilters((prev) =>
        prev.search === trimmed ? prev : { ...prev, search: trimmed, page: 1 }
      );
    }, 300);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const [viewMode, setViewMode] = useState<"split" | "grid" | "map">("split");
  const [activeId, setActiveId] = useState<string | null>(null);
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  const handleSelectProperty = useCallback((id: string) => {
    setActiveId(id);
  }, []);

  const handleHoverStart = useCallback((id: string) => {
    setHoveredId(id);
  }, []);

  const handleHoverEnd = useCallback((id: string) => {
    setHoveredId((prev) => (prev === id ? null : prev));
  }, []);

  const { data: cities = [] } = useQuery({
    queryKey: queryKeys.cities,
    queryFn: fetchCities,
    staleTime: 15 * 60 * 1000,
  });

  const { data: areas = [] } = useQuery({
    queryKey: queryKeys.areas(filters.city_id),
    queryFn: () => fetchAreasByCity(filters.city_id!),
    enabled: Boolean(filters.city_id),
    staleTime: 15 * 60 * 1000,
  });

  const mapPinFilters = useMemo(
    () => ({
      search: filters.search,
      city_id: filters.city_id,
      area_id: filters.area_id,
      jurisdiction: filters.jurisdiction,
      property_type: filters.property_type,
      occupancy_preference: filters.occupancy_preference,
      electricity_meter: filters.electricity_meter,
      min_rent: filters.min_rent,
      max_rent: filters.max_rent,
      bedrooms: filters.bedrooms,
      is_furnished: filters.is_furnished,
      furnishing_status: filters.furnishing_status,
      govt_hiring_eligible: filters.govt_hiring_eligible,
    }),
    [
      filters.search,
      filters.city_id,
      filters.area_id,
      filters.jurisdiction,
      filters.property_type,
      filters.occupancy_preference,
      filters.electricity_meter,
      filters.min_rent,
      filters.max_rent,
      filters.bedrooms,
      filters.is_furnished,
      filters.furnishing_status,
      filters.govt_hiring_eligible,
    ]
  );

  // Fetch lightweight all-pages map pins only when non-pagination filters change
  const { data: mapPins = null } = useQuery({
    queryKey: queryKeys.propertyMapPins(mapPinFilters),
    queryFn: () => fetchPropertyMapPins(mapPinFilters),
    placeholderData: keepPreviousData,
    staleTime: 2 * 60 * 1000,
  });

  useEffect(() => {
    if (!mapPins) return;
    setActiveId((prev) =>
      prev && mapPins.some((pin) => pin.id === prev) ? prev : null
    );
  }, [mapPins]);

  const {
    data = null,
    isLoading: loading,
    error: queryError,
  } = useQuery({
    queryKey: queryKeys.publicProperties(filters),
    queryFn: () => fetchPublicProperties(filters),
    placeholderData: keepPreviousData,
  });

  const error =
    queryError instanceof Error ? queryError.message : null;

  function updateFilter<K extends keyof PropertySearchFilters>(
    key: K,
    value: PropertySearchFilters[K]
  ) {
    setFilters((prev) => ({
      ...prev,
      [key]: value,
      ...(key === "city_id" ? { area_id: undefined } : {}),
      page: 1,
    }));
  }

  function applyRentRange() {
    const min = minRentInput.trim() ? Number(minRentInput) : undefined;
    const max = maxRentInput.trim() ? Number(maxRentInput) : undefined;
    setFilters((prev) => ({
      ...prev,
      min_rent: min && Number.isFinite(min) ? min : undefined,
      max_rent: max && Number.isFinite(max) ? max : undefined,
      page: 1,
    }));
  }

  function applySearchNow() {
    const trimmed = searchInput.trim() || undefined;
    setFilters((prev) =>
      prev.search === trimmed ? prev : { ...prev, search: trimmed, page: 1 }
    );
  }

  function clearFilters() {
    setSearchInput("");
    setMinRentInput("");
    setMaxRentInput("");
    setFilters({ page: 1, page_size: 12 });
  }

  const items = data?.items ?? [];
  const total = data?.total ?? 0;

  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col">
      <PublicHeader />

      {/* Filter Bar */}
      <section
        aria-label="Property search filters"
        className="border-b border-border bg-card"
      >
        <div className="mx-auto max-w-[1440px] px-5 py-3.5 sm:px-6 space-y-3">
          {/* Keyword Search Bar */}
          <div className="relative max-w-2xl">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
            <input
              type="search"
              aria-label="Search rental listings"
              placeholder="Search listings by title, street, sector, or keyword (e.g. DHA Phase 5, upper portion, solar)..."
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") applySearchNow();
              }}
              className="w-full rounded-lg border border-input bg-background/50 py-2 pl-9 pr-9 text-sm text-foreground placeholder:text-muted-foreground focus:border-primary focus:bg-card focus:outline-none focus:ring-2 focus:ring-primary/15 transition-colors"
            />
            {searchInput && (
              <button
                type="button"
                onClick={() => {
                  setSearchInput("");
                  setFilters((prev) => ({ ...prev, search: undefined, page: 1 }));
                }}
                aria-label="Clear search query"
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            )}
          </div>

          {/* One-Click City & Cantonment Quick-Jump Pills */}
          <div
            className="flex items-center gap-1.5 overflow-x-auto no-scrollbar pb-0.5"
            role="group"
            aria-label="Quick city and Cantonment filters"
          >
            <button
              type="button"
              onClick={() =>
                setFilters((prev) => ({
                  ...prev,
                  city_id: undefined,
                  area_id: undefined,
                  jurisdiction: undefined,
                  page: 1,
                }))
              }
              className={`shrink-0 rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                !filters.city_id && !filters.jurisdiction
                  ? "border-[var(--navy)] bg-[var(--navy)] text-white shadow-2xs"
                  : "border-border bg-background text-muted-foreground hover:border-primary/40 hover:text-foreground"
              }`}
            >
              All Pakistan
            </button>
            {cities.map((c) => {
              const active =
                filters.city_id === c.id && filters.jurisdiction !== "cantonment";
              return (
                <button
                  key={c.id}
                  type="button"
                  onClick={() =>
                    setFilters((prev) => ({
                      ...prev,
                      city_id: active ? undefined : c.id,
                      area_id: undefined,
                      jurisdiction: undefined,
                      page: 1,
                    }))
                  }
                  className={`shrink-0 rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                    active
                      ? "border-transparent bg-[var(--primary-soft)] text-primary font-semibold"
                      : "border-border bg-card text-muted-foreground hover:border-primary/40 hover:text-foreground"
                  }`}
                >
                  {c.name}
                </button>
              );
            })}
            <button
              type="button"
              onClick={() =>
                setFilters((prev) => ({
                  ...prev,
                  city_id: undefined,
                  area_id: undefined,
                  jurisdiction:
                    prev.jurisdiction === "cantonment" ? undefined : "cantonment",
                  page: 1,
                }))
              }
              className={`shrink-0 inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                filters.jurisdiction === "cantonment"
                  ? "border-transparent bg-[var(--brass-soft)] text-[var(--brass-ink)] font-semibold"
                  : "border-transparent bg-[var(--brass-soft)]/50 text-[var(--brass-ink)] hover:border-[var(--brass)]"
              }`}
            >
              <Scale className="h-3 w-3 shrink-0" aria-hidden="true" />
              Cantonment Boards (1963 Act)
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Filter by city"
              value={filters.city_id ?? ""}
              onChange={(e) =>
                updateFilter("city_id", e.target.value ? Number(e.target.value) : undefined)
              }
              className={SELECT_CLASS}
            >
              <option value="">All cities</option>
              {cities.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by sector or locality"
              value={filters.area_id ?? ""}
              disabled={!filters.city_id}
              onChange={(e) =>
                updateFilter("area_id", e.target.value ? Number(e.target.value) : undefined)
              }
              className={`${SELECT_CLASS} disabled:bg-background disabled:text-muted-foreground`}
            >
              <option value="">All sectors</option>
              {areas.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by city or Cantt rent law"
              value={filters.jurisdiction ?? ""}
              onChange={(e) =>
                updateFilter(
                  "jurisdiction",
                  (e.target.value || undefined) as LegalJurisdiction | undefined
                )
              }
              className={SELECT_CLASS}
            >
              <option value="">All cities &amp; Cantt areas</option>
              {LOCAL_JURISDICTIONS.map((jur) => (
                <option key={jur} value={jur}>
                  {JURISDICTION_META[jur].label}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by property type"
              value={filters.property_type ?? ""}
              onChange={(e) =>
                updateFilter(
                  "property_type",
                  (e.target.value || undefined) as PropertyType | undefined
                )
              }
              className={SELECT_CLASS}
            >
              <option value="">All types</option>
              {PROPERTY_TYPE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by occupancy preference"
              value={filters.occupancy_preference ?? ""}
              onChange={(e) =>
                updateFilter(
                  "occupancy_preference",
                  (e.target.value || undefined) as OccupancyPreference | undefined
                )
              }
              className={SELECT_CLASS}
            >
              <option value="">Any occupancy</option>
              {OCCUPANCY_OPTIONS.filter((o) => o.value !== "any").map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by electricity meter"
              value={filters.electricity_meter ?? ""}
              onChange={(e) =>
                updateFilter(
                  "electricity_meter",
                  (e.target.value || undefined) as ElectricityMeterType | undefined
                )
              }
              className={SELECT_CLASS}
            >
              <option value="">Any electricity meter</option>
              {ELECTRICITY_METER_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            <select
              aria-label="Minimum bedrooms"
              value={filters.bedrooms ?? ""}
              onChange={(e) =>
                updateFilter("bedrooms", e.target.value ? Number(e.target.value) : undefined)
              }
              className={SELECT_CLASS}
            >
              <option value="">Any beds</option>
              <option value="1">1+ bed</option>
              <option value="2">2+ beds</option>
              <option value="3">3+ beds</option>
              <option value="4">4+ beds</option>
            </select>

            <div className="flex items-center gap-1.5">
              <input
                type="number"
                inputMode="numeric"
                placeholder="Min PKR"
                value={minRentInput}
                onChange={(e) => setMinRentInput(e.target.value)}
                onBlur={applyRentRange}
                onKeyDown={(e) => e.key === "Enter" && applyRentRange()}
                className="w-24 rounded-md border border-input bg-card px-2.5 py-2 text-xs tabular-nums text-foreground focus:border-primary focus:outline-none"
              />
              <span className="text-xs text-muted-foreground">to</span>
              <input
                type="number"
                inputMode="numeric"
                placeholder="Max PKR"
                value={maxRentInput}
                onChange={(e) => setMaxRentInput(e.target.value)}
                onBlur={applyRentRange}
                onKeyDown={(e) => e.key === "Enter" && applyRentRange()}
                className="w-24 rounded-md border border-input bg-card px-2.5 py-2 text-xs tabular-nums text-foreground focus:border-primary focus:outline-none"
              />
            </div>

            <select
              aria-label="Filter by furnishing status"
              value={filters.furnishing_status ?? ""}
              onChange={(e) =>
                updateFilter(
                  "furnishing_status",
                  (e.target.value || undefined) as FurnishingStatus | undefined
                )
              }
              className={SELECT_CLASS}
            >
              <option value="">Any furnishing</option>
              {FURNISHING_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            <button
              type="button"
              aria-pressed={Boolean(filters.govt_hiring_eligible)}
              onClick={() =>
                updateFilter(
                  "govt_hiring_eligible",
                  filters.govt_hiring_eligible ? undefined : true
                )
              }
              className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-2 text-xs font-medium transition-colors ${
                filters.govt_hiring_eligible
                  ? "border-[var(--jade)] bg-[var(--jade-soft)] text-[var(--jade-ink)]"
                  : "border-input bg-card text-muted-foreground hover:bg-background"
              }`}
            >
              <Landmark className="h-3.5 w-3.5" aria-hidden="true" />
              Govt Hiring
            </button>

            <button
              type="button"
              onClick={clearFilters}
              className="inline-flex items-center gap-1 rounded-md px-2.5 py-2 text-xs font-medium text-muted-foreground hover:bg-background hover:text-foreground"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Reset
            </button>
          </div>
        </div>
      </section>

      {/* Main Discovery Workspace */}
      <main className="mx-auto flex w-full max-w-[1440px] flex-1 flex-col px-5 py-5 sm:px-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="font-heading text-xl font-semibold text-foreground">
              Pakistani residential rentals
            </h1>
            <p className="text-xs text-muted-foreground tabular-nums">
              {loading
                ? "Searching available properties..."
                : `${total} available ${total === 1 ? "property" : "properties"} across Pakistan`}
            </p>
          </div>

          <div
            className="inline-flex rounded-md border border-border bg-card p-0.5"
            role="group"
            aria-label="Display mode"
          >
            <button
              type="button"
              aria-pressed={viewMode === "split"}
              onClick={() => setViewMode("split")}
              className={`hidden lg:inline-flex items-center gap-1.5 rounded px-2.5 py-1.5 text-xs font-medium ${
                viewMode === "split"
                  ? "bg-primary text-white"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              <Columns2 className="h-3.5 w-3.5" aria-hidden="true" />
              Split view
            </button>
            <button
              type="button"
              aria-pressed={viewMode === "grid"}
              onClick={() => setViewMode("grid")}
              className={`inline-flex items-center gap-1.5 rounded px-2.5 py-1.5 text-xs font-medium ${
                viewMode === "grid"
                  ? "bg-primary text-white"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              <LayoutGrid className="h-3.5 w-3.5" aria-hidden="true" />
              List
            </button>
            <button
              type="button"
              aria-pressed={viewMode === "map"}
              onClick={() => setViewMode("map")}
              className={`inline-flex items-center gap-1.5 rounded px-2.5 py-1.5 text-xs font-medium ${
                viewMode === "map"
                  ? "bg-primary text-white"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              <MapIcon className="h-3.5 w-3.5" aria-hidden="true" />
              Map
            </button>
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-lg border border-[var(--destructive)]/30 bg-card px-4 py-3 text-sm text-[var(--destructive-ink)]"
          >
            {error}
          </div>
        )}

        <div
          className={`grid flex-1 gap-5 ${
            viewMode === "split" ? "lg:grid-cols-12" : "grid-cols-1"
          }`}
        >
          {/* Listings Column */}
          {viewMode !== "map" && (
            <div
              className={`space-y-3 ${
                viewMode === "split" ? "lg:col-span-6" : ""
              }`}
            >
              {loading ? (
                <div className="flex items-center gap-2.5 rounded-xl border border-border bg-card shadow-xs p-8 text-sm text-muted-foreground">
                  <Loader2 className="h-4 w-4 animate-spin text-primary" />
                  <span>Loading verified Pakistani listings...</span>
                </div>
              ) : items.length === 0 ? (
                <div className="rounded-xl border border-border bg-card shadow-xs p-10 text-center space-y-2.5">
                  <h2 className="font-heading text-base font-semibold text-foreground">
                    No active properties match your filters
                  </h2>
                  <p className="text-sm text-muted-foreground">
                    Widen your rent range or clear a utility or occupancy filter to see available homes.
                  </p>
                  <button
                    type="button"
                    onClick={clearFilters}
                    className="mt-1 rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
                  >
                    Reset filters
                  </button>
                </div>
              ) : (
                <div
                  className={
                    viewMode === "grid"
                      ? "grid gap-4 md:grid-cols-2"
                      : "space-y-3"
                  }
                >
                  {items.map((prop) => (
                    <PropertyDiscoveryCard
                      key={prop.id}
                      property={prop}
                      isSelected={activeId === prop.id}
                      onSelect={handleSelectProperty}
                      onHoverStart={handleHoverStart}
                      onHoverEnd={handleHoverEnd}
                    />
                  ))}
                </div>
              )}

              {data && data.total_pages > 1 && (
                <div className="flex items-center justify-between pt-2 text-xs text-muted-foreground">
                  <span className="tabular-nums">
                    Page {data.page} of {data.total_pages}
                  </span>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={data.page <= 1}
                      onClick={() =>
                        setFilters((p) => ({ ...p, page: Math.max(1, (p.page ?? 1) - 1) }))
                      }
                      className="rounded-md border border-border bg-card px-3 py-1.5 font-medium text-foreground hover:bg-muted disabled:opacity-45"
                    >
                      Previous
                    </button>
                    <button
                      type="button"
                      disabled={data.page >= data.total_pages}
                      onClick={() =>
                        setFilters((p) => ({ ...p, page: (p.page ?? 1) + 1 }))
                      }
                      className="rounded-md border border-border bg-card px-3 py-1.5 font-medium text-foreground hover:bg-muted disabled:opacity-45"
                    >
                      Next
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Interactive Property Map */}
          {viewMode !== "grid" && (
            <div
              className={
                viewMode === "split"
                  ? "hidden lg:block lg:col-span-6 lg:sticky lg:top-[76px] lg:h-[calc(100vh-148px)] lg:min-h-[440px]"
                  : "h-[calc(100vh-220px)] min-h-[500px]"
              }
            >
              <PropertiesMapView
                properties={items}
                pins={mapPins ?? undefined}
                activePropertyId={activeId}
                hoveredPropertyId={hoveredId}
                onSelectProperty={setActiveId}
              />
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
