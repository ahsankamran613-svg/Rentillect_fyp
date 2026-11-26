/**
 * Rentillect — MapLibre GL Client Configuration (Phase 2 / Module 2)
 *
 * Configures MapLibre GL v6's Web Worker URL to load cleanly from `/public`
 * under Next.js 15 webpack bundling (avoiding module-script MIME errors) and
 * exports shared map primitives + Carto Voyager basemap style URL.
 */

import {
  LngLatBounds,
  Map as MapLibreMap,
  Marker,
  NavigationControl,
  Popup,
  setWorkerUrl,
  type GeoJSONSource,
  type MapLayerMouseEvent,
} from "maplibre-gl";

if (typeof window !== "undefined") {
  setWorkerUrl("/maplibre-gl-worker.mjs");
}

export const MAP_STYLE_URL =
  process.env.NEXT_PUBLIC_MAP_STYLE_URL ||
  "https://basemaps.cartocdn.com/gl/voyager-gl-style/style.json";

export { LngLatBounds, MapLibreMap, Marker, NavigationControl, Popup };
export type { GeoJSONSource, MapLayerMouseEvent };
