"""
Rentillect — Locations & Properties API Router (Phase 2 / Module 2)

Exposes public Pakistani city/area/jurisdiction lookups, public property
discovery search & detail pages, and authenticated Landlord CRUD + Cloudinary
photo management endpoints.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.db import get_supabase_admin
from app.dependencies import get_current_user, get_optional_current_user, require_role
from app.models.profile import AuthenticatedUser
from app.models.property import (
    AreaOut,
    CityOut,
    CloudinaryUploadSignatureOut,
    FurnishingStatus,
    GovtHiringMode,
    LegalJurisdiction,
    MeterType,
    OccupancyPreference,
    PropertyCreateRequest,
    PropertyDetailOut,
    PropertyImageCreate,
    PropertyImageOut,
    PropertyListResponse,
    PropertyMapPinOut,
    PropertyReviewCreateRequest,
    PropertyReviewOut,
    PropertyReviewsResponse,
    PropertySummaryOut,
    PropertyType,
    PropertyUpdateRequest,
    PropertyViewOut,
)
from app.services.property_service import (
    add_property_image,
    create_cloudinary_upload_signature,
    create_property,
    delete_property_image,
    delete_property_review,
    delist_property,
    get_property_detail,
    list_areas_by_city,
    list_cities,
    list_my_properties,
    list_property_map_pins,
    list_property_reviews,
    record_property_view,
    search_properties,
    update_property,
    upsert_property_review,
)

locations_router = APIRouter(prefix="/locations", tags=["locations"])
router = APIRouter(prefix="/properties", tags=["properties"])


def _require_db():
    """Return configured Supabase admin client or raise HTTP 503."""
    sb = get_supabase_admin()
    if sb is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database client is not configured.",
        )
    return sb


# ---------------------------------------------------------------------------
# Public Location Lookups
# ---------------------------------------------------------------------------
@locations_router.get("/cities", response_model=list[CityOut])
def get_cities() -> list[CityOut]:
    """List seeded Pakistani cities with MapLibre GL camera center coordinates."""
    return list_cities(_require_db())


@locations_router.get("/cities/{city_id}/areas", response_model=list[AreaOut])
def get_city_areas(city_id: int) -> list[AreaOut]:
    """List sectors/areas for a city along with their statutory legal jurisdiction."""
    return list_areas_by_city(_require_db(), city_id)


# ---------------------------------------------------------------------------
# Property Discovery & Landlord CRUD
# ---------------------------------------------------------------------------
@router.get("", response_model=PropertyListResponse)
def list_public_properties(
    city_id: int | None = Query(default=None, gt=0),
    area_id: int | None = Query(default=None, gt=0),
    jurisdiction: LegalJurisdiction | None = Query(default=None),
    property_type: PropertyType | None = Query(default=None),
    occupancy_preference: OccupancyPreference | None = Query(default=None),
    electricity_meter: MeterType | None = Query(default=None),
    min_rent: float | None = Query(default=None, ge=0),
    max_rent: float | None = Query(default=None, ge=0),
    bedrooms: int | None = Query(default=None, ge=0),
    is_furnished: bool | None = Query(default=None),
    furnishing_status: FurnishingStatus | None = Query(default=None),
    govt_hiring_eligible: bool | None = Query(default=None),
    govt_hiring_mode: GovtHiringMode | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
) -> PropertyListResponse:
    """Paginated public discovery search over active Pakistani rental listings."""
    return search_properties(
        _require_db(),
        city_id=city_id,
        area_id=area_id,
        jurisdiction=jurisdiction,
        property_type=property_type,
        occupancy_preference=occupancy_preference,
        electricity_meter=electricity_meter,
        min_rent=min_rent,
        max_rent=max_rent,
        bedrooms=bedrooms,
        is_furnished=is_furnished,
        furnishing_status=furnishing_status,
        govt_hiring_eligible=govt_hiring_eligible,
        govt_hiring_mode=govt_hiring_mode,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.get("/map-pins", response_model=list[PropertyMapPinOut])
def get_public_property_map_pins(
    city_id: int | None = Query(default=None, gt=0),
    area_id: int | None = Query(default=None, gt=0),
    jurisdiction: LegalJurisdiction | None = Query(default=None),
    property_type: PropertyType | None = Query(default=None),
    occupancy_preference: OccupancyPreference | None = Query(default=None),
    electricity_meter: MeterType | None = Query(default=None),
    min_rent: float | None = Query(default=None, ge=0),
    max_rent: float | None = Query(default=None, ge=0),
    bedrooms: int | None = Query(default=None, ge=0),
    is_furnished: bool | None = Query(default=None),
    furnishing_status: FurnishingStatus | None = Query(default=None),
    govt_hiring_eligible: bool | None = Query(default=None),
    govt_hiring_mode: GovtHiringMode | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
    min_lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    max_lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    min_lng: float | None = Query(default=None, ge=-180.0, le=180.0),
    max_lng: float | None = Query(default=None, ge=-180.0, le=180.0),
    limit: int = Query(default=2000, ge=1, le=5000),
) -> list[PropertyMapPinOut]:
    """Return lightweight `(id, latitude, longitude, rent_amount)` pins for all matching active listings."""
    return list_property_map_pins(
        _require_db(),
        city_id=city_id,
        area_id=area_id,
        jurisdiction=jurisdiction,
        property_type=property_type,
        occupancy_preference=occupancy_preference,
        electricity_meter=electricity_meter,
        min_rent=min_rent,
        max_rent=max_rent,
        bedrooms=bedrooms,
        is_furnished=is_furnished,
        furnishing_status=furnishing_status,
        govt_hiring_eligible=govt_hiring_eligible,
        govt_hiring_mode=govt_hiring_mode,
        search=search,
        min_lat=min_lat,
        max_lat=max_lat,
        min_lng=min_lng,
        max_lng=max_lng,
        limit=limit,
    )


@router.get("/mine", response_model=list[PropertySummaryOut])
def get_my_properties(
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> list[PropertySummaryOut]:
    """List all properties owned by the authenticated landlord across every status."""
    return list_my_properties(_require_db(), current_user.id)


@router.get("/{property_id}", response_model=PropertyDetailOut)
def get_property(
    property_id: str,
    current_user: AuthenticatedUser | None = Depends(get_optional_current_user),
) -> PropertyDetailOut:
    """Fetch complete property details, image gallery, coordinates, and owner info."""
    return get_property_detail(_require_db(), property_id, current_user=current_user)


@router.post("", response_model=PropertyDetailOut, status_code=status.HTTP_201_CREATED)
def post_property(
    payload: PropertyCreateRequest,
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> PropertyDetailOut:
    """Create a property listing; jurisdiction is auto-derived server-side from `area_id`."""
    return create_property(_require_db(), current_user.id, payload)


@router.patch("/{property_id}", response_model=PropertyDetailOut)
def patch_property(
    property_id: str,
    payload: PropertyUpdateRequest,
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> PropertyDetailOut:
    """Update an owned property; re-syncs `jurisdiction` if `area_id` changed."""
    return update_property(_require_db(), property_id, current_user.id, payload)


@router.delete("/{property_id}", response_model=PropertySummaryOut)
def delete_property(
    property_id: str,
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> PropertySummaryOut:
    """Soft-delist an owned property (`status='delisted'`). Blocks if `status='occupied'`."""
    return delist_property(_require_db(), property_id, current_user.id)


# ---------------------------------------------------------------------------
# Property Images (Backend-Signed Cloudinary Uploads + Cleanup)
# ---------------------------------------------------------------------------
@router.post(
    "/{property_id}/images/sign",
    response_model=CloudinaryUploadSignatureOut,
)
def sign_property_image_upload(
    property_id: str,
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> CloudinaryUploadSignatureOut:
    """Issue a signed Cloudinary upload token scoped strictly to `rentillect/properties/{owner}/{property}`."""
    return create_cloudinary_upload_signature(_require_db(), property_id, current_user.id)


@router.post(
    "/{property_id}/images",
    response_model=PropertyImageOut,
    status_code=status.HTTP_201_CREATED,
)
def post_property_image(
    property_id: str,
    payload: PropertyImageCreate,
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> PropertyImageOut:
    """Persist Cloudinary image metadata on an owned listing (first photo defaults cover)."""
    return add_property_image(_require_db(), property_id, current_user.id, payload)


@router.delete("/{property_id}/images/{img_id}")
def remove_property_image(
    property_id: str,
    img_id: str,
    current_user: AuthenticatedUser = Depends(require_role("landlord")),
) -> dict[str, Any]:
    """Delete a listing image from both Cloudinary storage and `property_images`."""
    return delete_property_image(_require_db(), property_id, img_id, current_user.id)


# ---------------------------------------------------------------------------
# Property Views Counter & Public Reviews
# ---------------------------------------------------------------------------
@router.post("/{property_id}/view", response_model=PropertyViewOut)
def post_property_view(
    property_id: str,
    current_user: AuthenticatedUser | None = Depends(get_optional_current_user),
) -> PropertyViewOut:
    """Record a listing view for popularity tracking (ignores owner self-views)."""
    return record_property_view(_require_db(), property_id, current_user=current_user)


@router.get("/{property_id}/reviews", response_model=PropertyReviewsResponse)
def get_property_reviews(property_id: str) -> PropertyReviewsResponse:
    """List all public property reviews and aggregate rating stats."""
    return list_property_reviews(_require_db(), property_id)


@router.post(
    "/{property_id}/reviews",
    response_model=PropertyReviewOut,
    status_code=status.HTTP_201_CREATED,
)
def post_property_review(
    property_id: str,
    payload: PropertyReviewCreateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> PropertyReviewOut:
    """Submit or update a review (open to any logged-in non-owner; auto-tags verified visitors)."""
    return upsert_property_review(_require_db(), property_id, current_user.id, payload)


@router.delete("/{property_id}/reviews/{review_id}")
def remove_property_review(
    property_id: str,
    review_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Delete a property review (author or admin only)."""
    return delete_property_review(_require_db(), property_id, review_id, current_user)
