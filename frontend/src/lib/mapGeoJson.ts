/**
 * Rentillect — Pure GeoJSON Builders for WebGL Property Map Layers
 *
 * Transforms filtered rental properties or lightweight `PropertyMapPin` records
 * into compact GeoJSON FeatureCollections consumed by MapLibre GL's GPU-accelerated
 * clustered circle/symbol layers and the 0–2 feature active/hover highlight overlay.
 */

import { formatCompactPKR } from "@/lib/propertyMeta";
import type { PropertyMapPin, PropertySummary } from "@/types";

export interface PropertyPinFeatureProperties {
  id: string;
  title: string;
  rentAmount: number;
  priceLabel: string;
}

export interface HighlightFeatureProperties {
  id: string;
  priceLabel: string;
  state: "selected" | "hovered";
}

export type MappablePinInput = Pick<
  PropertySummary,
  "id" | "latitude" | "longitude" | "rent_amount"
> & {
  title?: string;
};

export type MappablePin = PropertyMapPin & {
  title?: string;
};

export type MappableProperty = PropertySummary & {
  latitude: number;
  longitude: number;
};

export function isMappableProperty<T extends MappablePinInput>(
  property: T
): property is T & { latitude: number; longitude: number } {
  return (
    typeof property.latitude === "number" &&
    typeof property.longitude === "number" &&
    Number.isFinite(property.latitude) &&
    Number.isFinite(property.longitude) &&
    property.latitude >= -90 &&
    property.latitude <= 90 &&
    property.longitude >= -180 &&
    property.longitude <= 180
  );
}

export function buildPropertiesGeoJson(
  properties: readonly MappablePinInput[]
): GeoJSON.FeatureCollection<GeoJSON.Point, PropertyPinFeatureProperties> {
  const features: GeoJSON.Feature<
    GeoJSON.Point,
    PropertyPinFeatureProperties
  >[] = [];

  for (const prop of properties) {
    if (!isMappableProperty(prop)) continue;
    features.push({
      type: "Feature",
      geometry: {
        type: "Point",
        coordinates: [prop.longitude, prop.latitude],
      },
      properties: {
        id: prop.id,
        title: prop.title ?? "",
        rentAmount: prop.rent_amount,
        priceLabel: formatCompactPKR(prop.rent_amount),
      },
    });
  }

  return {
    type: "FeatureCollection",
    features,
  };
}

export function buildHighlightGeoJson(
  mappableById: ReadonlyMap<string, MappablePin>,
  activePropertyId: string | null,
  hoveredPropertyId: string | null
): GeoJSON.FeatureCollection<GeoJSON.Point, HighlightFeatureProperties> {
  const features: GeoJSON.Feature<GeoJSON.Point, HighlightFeatureProperties>[] =
    [];

  if (hoveredPropertyId && hoveredPropertyId !== activePropertyId) {
    const hovered = mappableById.get(hoveredPropertyId);
    if (hovered) {
      features.push({
        type: "Feature",
        geometry: {
          type: "Point",
          coordinates: [hovered.longitude, hovered.latitude],
        },
        properties: {
          id: hovered.id,
          priceLabel: formatCompactPKR(hovered.rent_amount),
          state: "hovered",
        },
      });
    }
  }

  if (activePropertyId) {
    const selected = mappableById.get(activePropertyId);
    if (selected) {
      features.push({
        type: "Feature",
        geometry: {
          type: "Point",
          coordinates: [selected.longitude, selected.latitude],
        },
        properties: {
          id: selected.id,
          priceLabel: formatCompactPKR(selected.rent_amount),
          state: "selected",
        },
      });
    }
  }

  return {
    type: "FeatureCollection",
    features,
  };
}
