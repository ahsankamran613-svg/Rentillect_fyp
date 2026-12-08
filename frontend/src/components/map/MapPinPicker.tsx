"use client";

/**
 * Rentillect — MapLibre GL Pin Picker & Detail Map (Phase 2 / Module 2)
 *
 * Renders an API-key-free MapLibre GL JS map (Carto Voyager basemap).
 * Automatically `flyTo`s when the landlord picks a City or Sector/Area, and
 * supports dragging or clicking to set exact WGS84 coordinates. Also supports
 * `readOnly` mode for Property Detail pages.
 */

import { useEffect, useRef } from "react";
import {
  MAP_STYLE_URL,
  MapLibreMap,
  Marker,
  NavigationControl,
} from "@/lib/maplibre";

const PAKISTAN_DEFAULT_CENTER: [number, number] = [73.0479, 33.6844]; // Islamabad

interface MapPinPickerProps {
  latitude: number | null;
  longitude: number | null;
  focusLat?: number | null;
  focusLng?: number | null;
  focusZoom?: number;
  readOnly?: boolean;
  heightClassName?: string;
  onChange?: (lat: number, lng: number) => void;
}

export function MapPinPicker({
  latitude,
  longitude,
  focusLat,
  focusLng,
  focusZoom = 13,
  readOnly = false,
  heightClassName = "h-80",
  onChange,
}: MapPinPickerProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const markerRef = useRef<Marker | null>(null);
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;

  const initialLng = longitude ?? focusLng ?? PAKISTAN_DEFAULT_CENTER[0];
  const initialLat = latitude ?? focusLat ?? PAKISTAN_DEFAULT_CENTER[1];

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = new MapLibreMap({
      container: containerRef.current,
      style: MAP_STYLE_URL,
      center: [initialLng, initialLat],
      zoom: latitude != null && longitude != null ? 14 : focusZoom,
    });

    map.addControl(new NavigationControl({ showCompass: false }), "top-right");

    const marker = new Marker({
      color: "#1D4ED8",
      draggable: !readOnly,
    })
      .setLngLat([initialLng, initialLat])
      .addTo(map);

    if (!readOnly) {
      marker.on("dragend", () => {
        const pos = marker.getLngLat();
        onChangeRef.current?.(Number(pos.lat.toFixed(6)), Number(pos.lng.toFixed(6)));
      });

      map.on("click", (ev) => {
        const { lat, lng } = ev.lngLat;
        marker.setLngLat([lng, lat]);
        onChangeRef.current?.(Number(lat.toFixed(6)), Number(lng.toFixed(6)));
      });
    }

    mapRef.current = map;
    markerRef.current = marker;

    return () => {
      marker.remove();
      map.remove();
      mapRef.current = null;
      markerRef.current = null;
    };
    // Map initializes once; subsequent updates fly smoothly via effects below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [readOnly]);

  // Smoothly fly camera when City or Area selection changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map || focusLat == null || focusLng == null) return;

    map.flyTo({
      center: [focusLng, focusLat],
      zoom: focusZoom,
      duration: 750,
      essential: true,
    });
  }, [focusLat, focusLng, focusZoom]);

  // Keep marker synced with form state
  useEffect(() => {
    const marker = markerRef.current;
    if (!marker || latitude == null || longitude == null) return;
    marker.setLngLat([longitude, latitude]);
  }, [latitude, longitude]);

  return (
    <div className="space-y-2">
      <div
        ref={containerRef}
        className={`w-full overflow-hidden rounded-xl border border-transparent bg-muted ${heightClassName}`}
        aria-label={readOnly ? "Property location map" : "Interactive property map pin picker"}
      />
      {!readOnly && (
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
          <span>Click anywhere on the map or drag the pin to set the exact street location.</span>
          {latitude != null && longitude != null && (
            <span className="font-mono tabular-nums font-medium text-foreground">
              {latitude.toFixed(5)}, {longitude.toFixed(5)}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
