"use client";

/**
 * Rentillect — MapLibre GL Discovery Atlas (Phase 2 / Module 2)
 *
 * Renders all matching Pakistani properties on a single GPU-accelerated WebGL
 * GeoJSON source with Web-Worker Supercluster clustering:
 *   - Zoomed out / dense areas: Multani Cobalt / Civic Navy cluster circles with listing counts.
 *   - Zoomed in / individual homes: compact, clutter-free circle dots (+ collision-
 *     checked compact PKR labels at street zoom >= 14).
 *   - Hover / selection: a 0–2 feature GPU highlight layer + one reusable MapLibre
 *     Popup price pill (zero per-property DOM markers, zero transform collisions).
 *   - Off-page pin clicks: loads full listing preview details on demand and caches
 *     them locally so clicking any clustered dot across all pages opens a rich card.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  LngLatBounds,
  MAP_STYLE_URL,
  MapLibreMap,
  NavigationControl,
  Popup,
  type GeoJSONSource,
  type MapLayerMouseEvent,
} from "@/lib/maplibre";
import { Loader2, MapPin, X } from "lucide-react";

import { fetchPropertyById, formatPKR } from "@/lib/api";
import { optimizeCloudinaryUrl } from "@/lib/cloudinary";
import {
  buildHighlightGeoJson,
  buildPropertiesGeoJson,
  isMappableProperty,
  type MappablePin,
} from "@/lib/mapGeoJson";
import {
  formatAreaSize,
  formatCompactPKR,
  getPropertyTypeLabel,
} from "@/lib/propertyMeta";
import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import type { PropertyMapPin, PropertySummary } from "@/types";

const DEFAULT_CENTER: [number, number] = [73.0479, 33.6844];

const SOURCE_ID = "rentillect-properties";
const HIGHLIGHT_SOURCE_ID = "rentillect-property-highlight";

const LAYER_CLUSTER_HALO = "property-clusters-halo";
const LAYER_CLUSTERS = "property-clusters";
const LAYER_CLUSTER_COUNT = "property-cluster-count";
const LAYER_DOTS = "property-dots";
const LAYER_PRICE_LABELS = "property-price-labels";
const LAYER_HIGHLIGHT_HALO = "property-highlight-halo";
const LAYER_HIGHLIGHT_DOT = "property-highlight-dot";

interface PropertiesMapViewProps {
  properties: PropertySummary[];
  /** Optional all-pages lightweight pin feed (`GET /api/v1/properties/map-pins`). */
  pins?: PropertyMapPin[];
  activePropertyId: string | null;
  hoveredPropertyId: string | null;
  onSelectProperty: (id: string | null) => void;
}

export function PropertiesMapView({
  properties,
  pins,
  activePropertyId,
  hoveredPropertyId,
  onSelectProperty,
}: PropertiesMapViewProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const styleReadyRef = useRef(false);
  const popupRef = useRef<Popup | null>(null);
  const popupElRef = useRef<HTMLDivElement | null>(null);
  const mapHoveredIdRef = useRef<string | null>(null);
  const previewCacheRef = useRef<Map<string, PropertySummary>>(new Map());

  const [fetchedPreview, setFetchedPreview] = useState<PropertySummary | null>(
    null
  );
  const [loadingPreviewId, setLoadingPreviewId] = useState<string | null>(null);

  const onSelectRef = useRef(onSelectProperty);
  onSelectRef.current = onSelectProperty;

  const activeIdRef = useRef(activePropertyId);
  activeIdRef.current = activePropertyId;

  const hoveredIdRef = useRef(hoveredPropertyId);
  hoveredIdRef.current = hoveredPropertyId;

  const propertiesById = useMemo(() => {
    const index = new Map<string, PropertySummary>();
    for (const prop of properties) {
      index.set(prop.id, prop);
      previewCacheRef.current.set(prop.id, prop);
    }
    return index;
  }, [properties]);

  const pinSourceList = pins ?? properties;

  const mappablePins = useMemo<MappablePin[]>(
    () => pinSourceList.filter(isMappableProperty),
    [pinSourceList]
  );

  const mappableById = useMemo(() => {
    const index = new Map<string, MappablePin>();
    for (const pin of mappablePins) {
      index.set(pin.id, pin);
    }
    return index;
  }, [mappablePins]);

  const mappableByIdRef = useRef(mappableById);
  mappableByIdRef.current = mappableById;

  const propertiesGeoJson = useMemo(
    () => buildPropertiesGeoJson(mappablePins),
    [mappablePins]
  );
  const propertiesGeoJsonRef = useRef(propertiesGeoJson);
  propertiesGeoJsonRef.current = propertiesGeoJson;

  const selectedPin = useMemo(
    () => (activePropertyId ? mappableById.get(activePropertyId) ?? null : null),
    [mappableById, activePropertyId]
  );

  // Hydrate preview card on demand when user clicks a map pin that is on another page
  useEffect(() => {
    if (!activePropertyId || !selectedPin) {
      setFetchedPreview(null);
      setLoadingPreviewId(null);
      return;
    }

    const fromPage = propertiesById.get(activePropertyId);
    if (fromPage) {
      setFetchedPreview(null);
      setLoadingPreviewId(null);
      return;
    }

    const cached = previewCacheRef.current.get(activePropertyId);
    if (cached) {
      setFetchedPreview(cached);
      setLoadingPreviewId(null);
      return;
    }

    let cancelled = false;
    setFetchedPreview(null);
    setLoadingPreviewId(activePropertyId);

    fetchPropertyById(activePropertyId)
      .then((detail) => {
        if (cancelled) return;
        previewCacheRef.current.set(detail.id, detail);
        setFetchedPreview(detail);
      })
      .catch(() => {
        if (!cancelled) {
          setFetchedPreview(null);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoadingPreviewId((prev) =>
            prev === activePropertyId ? null : prev
          );
        }
      });

    return () => {
      cancelled = true;
    };
  }, [activePropertyId, selectedPin, propertiesById]);

  const selectedProperty = useMemo<PropertySummary | null>(() => {
    if (!activePropertyId || !selectedPin) return null;
    const fromPage = propertiesById.get(activePropertyId);
    if (fromPage) return fromPage;
    if (fetchedPreview && fetchedPreview.id === activePropertyId) {
      return fetchedPreview;
    }
    return null;
  }, [activePropertyId, selectedPin, propertiesById, fetchedPreview]);

  // Sync the 0–2 feature GPU highlight layer + single floating price pill popup
  const syncHighlight = useCallback(() => {
    const map = mapRef.current;
    if (!map || !styleReadyRef.current) return;

    const effectiveHoveredId = hoveredIdRef.current ?? mapHoveredIdRef.current;
    const activeId = activeIdRef.current;
    const byId = mappableByIdRef.current;

    const highlightSource = map.getSource(HIGHLIGHT_SOURCE_ID) as
      | GeoJSONSource
      | undefined;
    if (highlightSource) {
      highlightSource.setData(
        buildHighlightGeoJson(byId, activeId, effectiveHoveredId)
      );
    }

    const popup = popupRef.current;
    const pillEl = popupElRef.current;
    if (!popup || !pillEl) return;

    const focusId = effectiveHoveredId ?? activeId;
    const focusPin = focusId ? byId.get(focusId) ?? null : null;

    if (!focusPin) {
      popup.remove();
      return;
    }

    const isSelectedFocus = focusPin.id === activeId;
    pillEl.textContent = formatCompactPKR(focusPin.rent_amount);
    pillEl.className = isSelectedFocus
      ? "rounded-full border border-white/90 bg-[#B4690E] px-2.5 py-0.5 text-[11px] font-semibold tabular-nums text-white shadow-md whitespace-nowrap"
      : "rounded-full border border-white/90 bg-[#0F172A] px-2.5 py-0.5 text-[11px] font-semibold tabular-nums text-white shadow-md whitespace-nowrap";

    popup.setLngLat([focusPin.longitude, focusPin.latitude]);
    if (!popup.isOpen()) {
      popup.addTo(map);
    }
  }, []);

  const syncHighlightRef = useRef(syncHighlight);
  syncHighlightRef.current = syncHighlight;

  // Initialize MapLibre GL once with WebGL clustered sources and layers
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = new MapLibreMap({
      container: containerRef.current,
      style: MAP_STYLE_URL,
      center: DEFAULT_CENTER,
      zoom: 10.5,
    });
    const isMobileViewport =
      typeof window !== "undefined" && window.innerWidth < 640;
    map.addControl(
      new NavigationControl({ showCompass: false }),
      isMobileViewport ? "bottom-right" : "top-right"
    );

    const pillEl = document.createElement("div");
    const popup = new Popup({
      closeButton: false,
      closeOnClick: false,
      anchor: "bottom",
      offset: 13,
      className: "rentillect-price-popup",
    }).setDOMContent(pillEl);

    mapRef.current = map;
    popupRef.current = popup;
    popupElRef.current = pillEl;
    styleReadyRef.current = false;

    const onLoad = () => {
      if (mapRef.current !== map) return;

      map.addSource(SOURCE_ID, {
        type: "geojson",
        data: propertiesGeoJsonRef.current,
        cluster: true,
        clusterMaxZoom: 13,
        clusterRadius: 44,
      });

      map.addSource(HIGHLIGHT_SOURCE_ID, {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });

      // 1. Subtle outer halo behind cluster circles
      map.addLayer({
        id: LAYER_CLUSTER_HALO,
        type: "circle",
        source: SOURCE_ID,
        filter: ["has", "point_count"],
        paint: {
          "circle-color": "#1D4ED8",
          "circle-opacity": 0.16,
          "circle-radius": [
            "step",
            ["get", "point_count"],
            21,
            10,
            25,
            50,
            29,
          ],
        },
      });

      // 2. Crisp Multani Cobalt -> Deep Civic Navy cluster circles
      map.addLayer({
        id: LAYER_CLUSTERS,
        type: "circle",
        source: SOURCE_ID,
        filter: ["has", "point_count"],
        paint: {
          "circle-color": [
            "step",
            ["get", "point_count"],
            "#1D4ED8",
            10,
            "#1E40AF",
            50,
            "#13213C",
          ],
          "circle-radius": [
            "step",
            ["get", "point_count"],
            14,
            10,
            17,
            50,
            21,
          ],
          "circle-stroke-width": 2,
          "circle-stroke-color": "#FFFFFF",
        },
      });

      // 3. Cluster listing count
      map.addLayer({
        id: LAYER_CLUSTER_COUNT,
        type: "symbol",
        source: SOURCE_ID,
        filter: ["has", "point_count"],
        layout: {
          "text-field": ["get", "point_count_abbreviated"],
          "text-font": ["Open Sans Bold", "Montserrat SemiBold"],
          "text-size": 12,
          "text-allow-overlap": true,
        },
        paint: {
          "text-color": "#FFFFFF",
        },
      });

      // 4. Individual unclustered properties rendered as small clean dots
      map.addLayer({
        id: LAYER_DOTS,
        type: "circle",
        source: SOURCE_ID,
        filter: ["!", ["has", "point_count"]],
        paint: {
          "circle-color": "#1D4ED8",
          "circle-radius": [
            "interpolate",
            ["linear"],
            ["zoom"],
            5,
            5.5,
            11,
            6.5,
            15,
            8,
          ],
          "circle-stroke-width": 2,
          "circle-stroke-color": "#FFFFFF",
          "circle-opacity": 0.96,
        },
      });

      // 5. Collision-checked compact PKR labels at street-level zoom only
      map.addLayer({
        id: LAYER_PRICE_LABELS,
        type: "symbol",
        source: SOURCE_ID,
        minzoom: 14,
        filter: ["!", ["has", "point_count"]],
        layout: {
          "text-field": ["get", "priceLabel"],
          "text-font": ["Open Sans Bold", "Montserrat SemiBold"],
          "text-size": 11,
          "text-offset": [0, -1.35],
          "text-anchor": "bottom",
          "text-allow-overlap": false,
          "text-padding": 6,
        },
        paint: {
          "text-color": "#13213C",
          "text-halo-color": "#FFFFFF",
          "text-halo-width": 1.8,
        },
      });

      // 6. Active / hovered dot outer halo (always on top, even over clusters)
      map.addLayer({
        id: LAYER_HIGHLIGHT_HALO,
        type: "circle",
        source: HIGHLIGHT_SOURCE_ID,
        paint: {
          "circle-color": [
            "match",
            ["get", "state"],
            "selected",
            "#B4690E",
            "#0F172A",
          ],
          "circle-opacity": [
            "match",
            ["get", "state"],
            "selected",
            0.26,
            0.18,
          ],
          "circle-radius": [
            "match",
            ["get", "state"],
            "selected",
            16,
            14,
          ],
        },
      });

      // 7. Active / hovered dot core
      map.addLayer({
        id: LAYER_HIGHLIGHT_DOT,
        type: "circle",
        source: HIGHLIGHT_SOURCE_ID,
        paint: {
          "circle-color": [
            "match",
            ["get", "state"],
            "selected",
            "#B4690E",
            "#0F172A",
          ],
          "circle-radius": [
            "match",
            ["get", "state"],
            "selected",
            9.5,
            8.5,
          ],
          "circle-stroke-width": 2.5,
          "circle-stroke-color": "#FFFFFF",
        },
      });

      styleReadyRef.current = true;
      syncHighlightRef.current();

      // Cluster click -> smoothly expand cluster
      map.on("click", LAYER_CLUSTERS, async (ev: MapLayerMouseEvent) => {
        const feature = ev.features?.[0];
        if (!feature || feature.geometry.type !== "Point") return;
        const clusterId = feature.properties?.cluster_id;
        if (typeof clusterId !== "number") return;

        const source = map.getSource(SOURCE_ID) as GeoJSONSource | undefined;
        if (!source) return;

        try {
          const expansionZoom = await source.getClusterExpansionZoom(clusterId);
          const [lng, lat] = feature.geometry.coordinates as [number, number];
          map.easeTo({
            center: [lng, lat],
            zoom: Math.min(expansionZoom + 0.5, 16),
            duration: 450,
          });
        } catch {
          // Cluster may have been replaced by a concurrent filter change
        }
      });

      // Individual dot or highlighted dot click -> select listing
      const handleDotClick = (ev: MapLayerMouseEvent) => {
        const id = ev.features?.[0]?.properties?.id;
        if (typeof id === "string") {
          onSelectRef.current(id);
        }
      };
      map.on("click", LAYER_DOTS, handleDotClick);
      map.on("click", LAYER_HIGHLIGHT_DOT, handleDotClick);

      // Pointer cursor & GPU hover preview for dots (zero React re-renders)
      const handleDotHover = (ev: MapLayerMouseEvent) => {
        map.getCanvas().style.cursor = "pointer";
        const id = ev.features?.[0]?.properties?.id;
        if (typeof id === "string" && mapHoveredIdRef.current !== id) {
          mapHoveredIdRef.current = id;
          syncHighlightRef.current();
        }
      };
      const handleDotLeave = () => {
        map.getCanvas().style.cursor = "";
        if (mapHoveredIdRef.current !== null) {
          mapHoveredIdRef.current = null;
          syncHighlightRef.current();
        }
      };

      map.on("mouseenter", LAYER_DOTS, handleDotHover);
      map.on("mousemove", LAYER_DOTS, handleDotHover);
      map.on("mouseleave", LAYER_DOTS, handleDotLeave);

      map.on("mouseenter", LAYER_CLUSTERS, () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", LAYER_CLUSTERS, () => {
        map.getCanvas().style.cursor = "";
      });
      map.on("mouseenter", LAYER_HIGHLIGHT_DOT, () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", LAYER_HIGHLIGHT_DOT, () => {
        map.getCanvas().style.cursor = "";
      });
    };

    map.on("load", onLoad);

    return () => {
      styleReadyRef.current = false;
      mapHoveredIdRef.current = null;
      popup.remove();
      popupRef.current = null;
      popupElRef.current = null;
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Push updated GeoJSON features and fit camera whenever filtered pin set changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (styleReadyRef.current) {
      const source = map.getSource(SOURCE_ID) as GeoJSONSource | undefined;
      source?.setData(propertiesGeoJson);
      syncHighlight();
    }

    if (mappablePins.length === 1) {
      map.flyTo({
        center: [mappablePins[0].longitude, mappablePins[0].latitude],
        zoom: 13.5,
        duration: 650,
      });
    } else if (mappablePins.length > 1) {
      const bounds = new LngLatBounds();
      mappablePins.forEach((p) => bounds.extend([p.longitude, p.latitude]));
      map.fitBounds(bounds, {
        padding: { top: 68, right: 68, bottom: 76, left: 40 },
        maxZoom: 13.5,
        duration: 700,
      });
    }
  }, [mappablePins, propertiesGeoJson, syncHighlight]);

  // Update GPU highlight + floating price pill when selection or list hover changes
  useEffect(() => {
    syncHighlight();
  }, [activePropertyId, hoveredPropertyId, syncHighlight]);

  // Pan smoothly ONLY when the selected pin changes (never on card hover)
  useEffect(() => {
    const map = mapRef.current;
    if (!selectedPin || !map) return;

    const currentZoom = map.getZoom();
    map.easeTo({
      center: [selectedPin.longitude, selectedPin.latitude],
      ...(currentZoom < 11 ? { zoom: 12.5 } : {}),
      duration: 450,
    });
  }, [selectedPin]);

  return (
    <div className="relative h-full w-full min-h-[420px] overflow-hidden rounded-xl border border-transparent bg-muted shadow-xs">
      <div
        ref={containerRef}
        className="h-full w-full"
        aria-label="Interactive rental property map"
      />

      {mappablePins.length === 0 && (
        <div className="pointer-events-none absolute inset-x-4 top-4 rounded-lg border border-border bg-card/95 px-3.5 py-2.5 text-xs text-muted-foreground shadow-xs">
          No pinned listings match these filters yet. Adjust your city, budget, or utility filters to view markers.
        </div>
      )}

      {selectedProperty ? (
        <div className="absolute inset-x-4 bottom-4 z-20 mx-auto max-w-md rounded-xl border border-border bg-card shadow-lg overflow-hidden">
          <div className="flex gap-3.5 p-3.5">
            <div className="h-24 w-28 shrink-0 overflow-hidden rounded-lg bg-muted">
              {selectedProperty.cover_image_url ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={optimizeCloudinaryUrl(selectedProperty.cover_image_url, {
                    width: 400,
                    height: 320,
                    crop: "fill",
                  })}
                  alt={selectedProperty.title}
                  loading="lazy"
                  decoding="async"
                  className="h-full w-full object-cover"
                />
              ) : (
                <div className="flex h-full w-full items-center justify-center text-muted-foreground">
                  <MapPin className="h-5 w-5" aria-hidden="true" />
                </div>
              )}
            </div>

            <div className="min-w-0 flex-1 space-y-1.5">
              <div className="flex items-start justify-between gap-2">
                <p className="font-heading text-base font-semibold tabular-nums text-foreground">
                  {formatPKR(selectedProperty.rent_amount)}
                  <span className="text-xs font-normal text-muted-foreground"> / month</span>
                </p>
                <button
                  type="button"
                  onClick={() => onSelectProperty(null)}
                  aria-label="Close property preview"
                  className="rounded p-0.5 text-muted-foreground hover:bg-muted hover:text-foreground"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              <h3 className="truncate font-heading text-sm font-semibold text-foreground">
                {selectedProperty.title}
              </h3>

              <p className="truncate text-xs text-muted-foreground">
                {selectedProperty.area_name}, {selectedProperty.city_name}
              </p>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <span>{formatAreaSize(selectedProperty.area_size, selectedProperty.area_unit)}</span>
                  <span>{getPropertyTypeLabel(selectedProperty.property_type)}</span>
                </div>
                <JurisdictionSeal jurisdiction={selectedProperty.jurisdiction} />
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between border-t border-[var(--divider)] bg-muted px-3.5 py-2">
            <span className="text-xs text-muted-foreground">
              {selectedProperty.bedrooms} bed, {selectedProperty.bathrooms} bath
            </span>
            <Link
              href={`/properties/${selectedProperty.id}`}
              className="rounded-lg bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground hover:bg-[var(--primary-hover)] shadow-glow"
            >
              View listing
            </Link>
          </div>
        </div>
      ) : (
        selectedPin && (
          <div className="absolute inset-x-4 bottom-4 z-20 mx-auto max-w-md rounded-xl border border-border bg-card shadow-lg overflow-hidden">
            <div className="flex items-center justify-between gap-3 px-3.5 py-3">
              <div className="min-w-0 space-y-1">
                <p className="font-heading text-base font-semibold tabular-nums text-foreground">
                  {formatPKR(selectedPin.rent_amount)}
                  <span className="text-xs font-normal text-muted-foreground"> / month</span>
                </p>
                <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  {loadingPreviewId === selectedPin.id ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-primary" aria-hidden="true" />
                      <span>Loading listing preview...</span>
                    </>
                  ) : (
                    <span>Open full listing dossier for details.</span>
                  )}
                </p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <Link
                  href={`/properties/${selectedPin.id}`}
                  className="rounded-lg bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground hover:bg-[var(--primary-hover)] shadow-glow"
                >
                  View listing
                </Link>
                <button
                  type="button"
                  onClick={() => onSelectProperty(null)}
                  aria-label="Close property preview"
                  className="rounded p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>
          </div>
        )
      )}
    </div>
  );
}
