"""
Rentillect — Property & Location Service (Phase 2 / Module 2)

Implements Supabase persistence for Pakistani cities, areas, properties, and
Cloudinary listing images. Enforces key Module 2 business invariants:
  1. Server-side jurisdiction derivation from `areas.jurisdiction` (so Cantt
     areas always tag `cantonment` regardless of client payload).
  2. Strict ownership checks on updates, delisting, and photo management.
  3. Soft-delisting (`status='delisted'`) blocked when `status='occupied'`.
  4. Best-effort Cloudinary asset destruction alongside DB deletion.
"""

from __future__ import annotations

import math
import re
import time
from typing import Any

from fastapi import HTTPException, status
from supabase import Client

from app.cache import (
    get_cached_area_by_id,
    get_cached_area_names,
    get_cached_areas_by_city,
    get_cached_cities,
    get_cached_cities_map,
    get_cached_city_names,
    run_parallel,
)
from app.config import get_settings
from app.models.profile import AuthenticatedUser
from app.models.property import (
    AreaOut,
    CityOut,
    CloudinaryUploadSignatureOut,
    PropertyCreateRequest,
    PropertyDetailOut,
    PropertyImageCreate,
    PropertyImageOut,
    PropertyListResponse,
    PropertyMapPinOut,
    PropertyOwnerSummary,
    PropertySummaryOut,
    PropertyUpdateRequest,
)


def list_cities(sb: Client) -> list[CityOut]:
    """Return all seeded Pakistani cities ordered alphabetically (15-min TTL cache)."""
    rows = get_cached_cities(sb)
    return [CityOut.model_validate(row) for row in rows]


def list_areas_by_city(sb: Client, city_id: int) -> list[AreaOut]:
    """Return all areas/sectors for a city along with their legal jurisdictions (15-min TTL cache)."""
    cities_map = get_cached_cities_map(sb)
    if int(city_id) not in cities_map:
        city_res = sb.table("cities").select("id").eq("id", city_id).limit(1).execute()
        if not city_res.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="City not found.",
            )

    areas_rows = get_cached_areas_by_city(sb, city_id)
    if not areas_rows:
        areas_rows = (
            sb.table("areas")
            .select("*")
            .eq("city_id", city_id)
            .order("name")
            .execute()
        ).data or []
    return [AreaOut.model_validate(row) for row in areas_rows]


def _fetch_area_for_jurisdiction(
    sb: Client,
    *,
    area_id: int,
    expected_city_id: int | None = None,
) -> dict[str, Any]:
    """Resolve an `areas` row and verify it belongs to `expected_city_id` if given.

    This is the single source of truth for `properties.jurisdiction` so Cantonment
    and Provincial rent statutes are never misrouted by client requests.
    """
    area = get_cached_area_by_id(sb, area_id)
    if not area:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Selected area does not exist.",
        )

    if expected_city_id is not None and int(area["city_id"]) != int(expected_city_id):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Selected area does not belong to the chosen city.",
        )
    return area


def _sort_property_images(images: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        images,
        key=lambda img: (not bool(img.get("is_cover")), int(img.get("display_order") or 0)),
    )


def _lookup_maps(
    sb: Client,
    property_rows: list[dict[str, Any]],
) -> tuple[dict[int, str], dict[int, str], dict[str, list[dict[str, Any]]]]:
    """Extract PostgREST embedded joins or batch-fetch cached city/area names + images."""
    if not property_rows:
        return {}, {}, {}

    city_map: dict[int, str] = {}
    area_map: dict[int, str] = {}
    images_map: dict[str, list[dict[str, Any]]] = {}

    missing_city_ids: set[int] = set()
    missing_area_ids: set[int] = set()
    missing_image_prop_ids: list[str] = []

    for r in property_rows:
        cid = r.get("city_id")
        if cid is not None:
            cid_int = int(cid)
            embedded_city = r.get("cities")
            if isinstance(embedded_city, dict) and embedded_city.get("name"):
                city_map[cid_int] = str(embedded_city["name"])
            else:
                missing_city_ids.add(cid_int)

        aid = r.get("area_id")
        if aid is not None:
            aid_int = int(aid)
            embedded_area = r.get("areas")
            if isinstance(embedded_area, dict) and embedded_area.get("name"):
                area_map[aid_int] = str(embedded_area["name"])
            else:
                missing_area_ids.add(aid_int)

        pid = str(r["id"]) if r.get("id") else ""
        if pid:
            embedded_imgs = r.get("property_images")
            if isinstance(embedded_imgs, list):
                images_map[pid] = _sort_property_images(embedded_imgs)
            else:
                missing_image_prop_ids.append(pid)

    tasks: list[tuple[str, Any]] = []
    if missing_city_ids:
        tasks.append(("cities", lambda: get_cached_city_names(sb, missing_city_ids)))
    if missing_area_ids:
        tasks.append(("areas", lambda: get_cached_area_names(sb, missing_area_ids)))
    if missing_image_prop_ids:
        tasks.append(
            (
                "images",
                lambda: (
                    sb.table("property_images")
                    .select("*")
                    .in_("property_id", missing_image_prop_ids)
                    .order("is_cover", desc=True)
                    .order("display_order")
                    .execute()
                ).data
                or [],
            )
        )

    if tasks:
        results = dict(
            zip(
                (k for k, _ in tasks),
                run_parallel(*(fn for _, fn in tasks)),
                strict=True,
            )
        )
        if "cities" in results:
            city_map.update(results["cities"])
        if "areas" in results:
            area_map.update(results["areas"])
        if "images" in results:
            for img in results["images"]:
                pid = str(img["property_id"])
                images_map.setdefault(pid, []).append(img)

    return city_map, area_map, images_map


def _hydrate_summary(
    row: dict[str, Any],
    city_map: dict[int, str],
    area_map: dict[int, str],
    images_map: dict[str, list[dict[str, Any]]],
) -> PropertySummaryOut:
    """Combine a raw `properties` row with joined city/area names and cover photo."""
    pid = str(row["id"])
    imgs = images_map.get(pid, [])
    cover = next((i["cloudinary_url"] for i in imgs if i.get("is_cover")), None)
    if cover is None and imgs:
        cover = imgs[0].get("cloudinary_url")

    clean_row = {
        k: v
        for k, v in row.items()
        if k not in ("cities", "areas", "property_images", "profiles")
    }
    enriched = {
        **clean_row,
        "city_name": city_map.get(int(row["city_id"])),
        "area_name": area_map.get(int(row["area_id"])),
        "cover_image_url": cover,
        "images_count": len(imgs),
        "amenities": row.get("amenities") or [],
    }
    return PropertySummaryOut.model_validate(enriched)


def _apply_public_property_filters(
    query: Any,
    *,
    city_id: int | None = None,
    area_id: int | None = None,
    jurisdiction: str | None = None,
    property_type: str | None = None,
    occupancy_preference: str | None = None,
    electricity_meter: str | None = None,
    min_rent: float | None = None,
    max_rent: float | None = None,
    bedrooms: int | None = None,
    is_furnished: bool | None = None,
    search: str | None = None,
) -> Any:
    """Apply shared public discovery filters to a PostgREST query on `properties`."""
    if search:
        sanitized = re.sub(r"[,()*%\\]", " ", search).strip()
        if sanitized:
            pattern = f"*{sanitized}*"
            query = query.or_(
                f"title.ilike.{pattern},description.ilike.{pattern},street_address.ilike.{pattern}"
            )
    if city_id is not None:
        query = query.eq("city_id", city_id)
    if area_id is not None:
        query = query.eq("area_id", area_id)
    if jurisdiction is not None:
        query = query.eq("jurisdiction", jurisdiction)
    if property_type is not None:
        query = query.eq("property_type", property_type)
    if occupancy_preference is not None:
        query = query.eq("occupancy_preference", occupancy_preference)
    if electricity_meter is not None:
        query = query.eq("electricity_meter", electricity_meter)
    if min_rent is not None:
        query = query.gte("rent_amount", min_rent)
    if max_rent is not None:
        query = query.lte("rent_amount", max_rent)
    if bedrooms is not None:
        query = query.gte("bedrooms", bedrooms)
    if is_furnished is not None:
        query = query.eq("is_furnished", is_furnished)
    return query


def search_properties(
    sb: Client,
    *,
    city_id: int | None = None,
    area_id: int | None = None,
    jurisdiction: str | None = None,
    property_type: str | None = None,
    occupancy_preference: str | None = None,
    electricity_meter: str | None = None,
    min_rent: float | None = None,
    max_rent: float | None = None,
    bedrooms: int | None = None,
    is_furnished: bool | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 12,
) -> PropertyListResponse:
    """Paginated public discovery search over `status='active'` properties."""
    query = _apply_public_property_filters(
        sb.table("properties")
        .select("*, cities(name), areas(name), property_images(*)", count="exact")
        .eq("status", "active"),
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
        search=search,
    )

    start = (page - 1) * page_size
    end = start + page_size - 1
    res = query.order("created_at", desc=True).range(start, end).execute()

    rows = res.data or []
    total = int(res.count if res.count is not None else len(rows))
    city_map, area_map, images_map = _lookup_maps(sb, rows)
    items = [_hydrate_summary(r, city_map, area_map, images_map) for r in rows]
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1

    return PropertyListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def list_property_map_pins(
    sb: Client,
    *,
    city_id: int | None = None,
    area_id: int | None = None,
    jurisdiction: str | None = None,
    property_type: str | None = None,
    occupancy_preference: str | None = None,
    electricity_meter: str | None = None,
    min_rent: float | None = None,
    max_rent: float | None = None,
    bedrooms: int | None = None,
    is_furnished: bool | None = None,
    search: str | None = None,
    min_lat: float | None = None,
    max_lat: float | None = None,
    min_lng: float | None = None,
    max_lng: float | None = None,
    limit: int = 2000,
) -> list[PropertyMapPinOut]:
    """Return lightweight `(id, latitude, longitude, rent_amount)` pins across all pages.

    Avoids joining `cities`, `areas`, or `property_images` so thousands of matching
    properties can be plotted on the MapLibre WebGL clustered canvas in milliseconds.
    """
    lat_lo = max(-90.0, min_lat) if min_lat is not None else -90.0
    lat_hi = min(90.0, max_lat) if max_lat is not None else 90.0
    lng_lo = max(-180.0, min_lng) if min_lng is not None else -180.0
    lng_hi = min(180.0, max_lng) if max_lng is not None else 180.0
    if lat_lo > lat_hi or lng_lo > lng_hi:
        return []

    chunk_size = 1000
    rows: list[dict[str, Any]] = []
    offset = 0
    while offset < limit:
        batch_end = min(offset + chunk_size - 1, limit - 1)
        query = _apply_public_property_filters(
            sb.table("properties")
            .select("id,latitude,longitude,rent_amount")
            .eq("status", "active")
            .gte("latitude", lat_lo)
            .lte("latitude", lat_hi)
            .gte("longitude", lng_lo)
            .lte("longitude", lng_hi),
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
            search=search,
        )
        batch = (
            query.order("created_at", desc=True)
            .range(offset, batch_end)
            .execute()
            .data
            or []
        )
        rows.extend(batch)
        if len(batch) < (batch_end - offset + 1):
            break
        offset += chunk_size

    pins: list[PropertyMapPinOut] = []
    for row in rows:
        lat = row.get("latitude")
        lng = row.get("longitude")
        rent = row.get("rent_amount")
        if lat is None or lng is None or rent is None:
            continue
        try:
            lat_f = float(lat)
            lng_f = float(lng)
            rent_f = float(rent)
        except (TypeError, ValueError):
            continue
        if not (math.isfinite(lat_f) and math.isfinite(lng_f) and math.isfinite(rent_f)):
            continue
        pins.append(
            PropertyMapPinOut(
                id=str(row["id"]),
                latitude=lat_f,
                longitude=lng_f,
                rent_amount=rent_f,
            )
        )
    return pins


def list_my_properties(sb: Client, owner_id: str) -> list[PropertySummaryOut]:
    """Return every property owned by the current landlord across all statuses."""
    res = (
        sb.table("properties")
        .select("*, cities(name), areas(name), property_images(*)")
        .eq("owner_id", owner_id)
        .order("created_at", desc=True)
        .execute()
    )
    rows = res.data or []
    city_map, area_map, images_map = _lookup_maps(sb, rows)
    return [_hydrate_summary(r, city_map, area_map, images_map) for r in rows]


def _can_view_non_active_property(
    sb: Client,
    row: dict[str, Any],
    current_user: AuthenticatedUser | None,
) -> bool:
    """Return True iff caller is the owner, an admin, or a tenant on a lease for this property."""
    if current_user is None:
        return False
    if str(row["owner_id"]) == str(current_user.id):
        return True
    if "admin" in current_user.roles:
        return True
    lease_rows = (
        sb.table("leases")
        .select("id")
        .eq("property_id", str(row["id"]))
        .eq("tenant_id", str(current_user.id))
        .limit(1)
        .execute()
    ).data or []
    return bool(lease_rows)


def get_property_detail(
    sb: Client,
    property_id: str,
    *,
    current_user: AuthenticatedUser | None = None,
    bypass_visibility: bool = False,
) -> PropertyDetailOut:
    """Return full property details, ordered gallery images, and owner contact info."""
    res = (
        sb.table("properties")
        .select("*, cities(name), areas(name), property_images(*), profiles(id,full_name,phone)")
        .eq("id", property_id)
        .limit(1)
        .execute()
    )
    rows = res.data or []
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found.",
        )

    row = rows[0]
    if (
        not bypass_visibility
        and str(row.get("status") or "") != "active"
        and not _can_view_non_active_property(sb, row, current_user)
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found.",
        )

    embedded_owner = row.get("profiles")
    owner_summary: PropertyOwnerSummary | None = None
    if isinstance(embedded_owner, dict) and embedded_owner.get("id"):
        owner_summary = PropertyOwnerSummary.model_validate(embedded_owner)
        city_map, area_map, images_map = _lookup_maps(sb, [row])
    else:
        (city_map, area_map, images_map), owner_res = run_parallel(
            lambda: _lookup_maps(sb, [row]),
            lambda: sb.table("profiles")
            .select("id,full_name,phone")
            .eq("id", row["owner_id"])
            .limit(1)
            .execute(),
        )
        if owner_res.data:
            owner_summary = PropertyOwnerSummary.model_validate(owner_res.data[0])

    summary = _hydrate_summary(row, city_map, area_map, images_map)
    imgs = [PropertyImageOut.model_validate(i) for i in images_map.get(str(row["id"]), [])]

    return PropertyDetailOut(
        **summary.model_dump(),
        images=imgs,
        owner=owner_summary,
    )


def create_property(
    sb: Client,
    owner_id: str,
    payload: PropertyCreateRequest,
) -> PropertyDetailOut:
    """Create a property listing with server-derived Pakistani legal jurisdiction."""
    area = _fetch_area_for_jurisdiction(
        sb,
        area_id=payload.area_id,
        expected_city_id=payload.city_id,
    )

    data = payload.model_dump(mode="json")
    data["owner_id"] = owner_id
    # Authoritative server-side rule: always mirror areas.jurisdiction
    data["jurisdiction"] = area["jurisdiction"]
    if data.get("latitude") is None and area.get("center_lat") is not None:
        data["latitude"] = area["center_lat"]
    if data.get("longitude") is None and area.get("center_lng") is not None:
        data["longitude"] = area["center_lng"]

    inserted = sb.table("properties").insert(data).execute()
    if not inserted.data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create property listing.",
        )

    return get_property_detail(sb, str(inserted.data[0]["id"]), bypass_visibility=True)


def _get_owned_property_row(sb: Client, property_id: str, owner_id: str) -> dict[str, Any]:
    """Fetch a property row and assert the caller is its owner (404/403)."""
    res = sb.table("properties").select("*").eq("id", property_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found.",
        )
    row = rows[0]
    if str(row["owner_id"]) != str(owner_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only modify your own property listings.",
        )
    return row


def update_property(
    sb: Client,
    property_id: str,
    owner_id: str,
    payload: PropertyUpdateRequest,
) -> PropertyDetailOut:
    """Update an owned property, automatically re-syncing `jurisdiction` if `area_id` changes."""
    existing = _get_owned_property_row(sb, property_id, owner_id)
    update_data = payload.model_dump(exclude_unset=True, mode="json")

    if not update_data:
        return get_property_detail(sb, property_id, bypass_visibility=True)

    # Occupied properties cannot have their status mutated while a lease is active
    if (
        existing.get("status") == "occupied"
        and "status" in update_data
        and update_data.get("status") != "occupied"
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot change status of an occupied property with an active lease.",
        )

    target_city_id = update_data.get("city_id", existing["city_id"])
    target_area_id = update_data.get("area_id", existing["area_id"])
    if "area_id" in update_data or "city_id" in update_data:
        area = _fetch_area_for_jurisdiction(
            sb,
            area_id=int(target_area_id),
            expected_city_id=int(target_city_id),
        )
        update_data["jurisdiction"] = area["jurisdiction"]

    sb.table("properties").update(update_data).eq("id", property_id).execute()
    return get_property_detail(sb, property_id, bypass_visibility=True)


def delist_property(sb: Client, property_id: str, owner_id: str) -> PropertySummaryOut:
    """Soft-delist a property (`status='delisted'`). Blocks if `status='occupied'`."""
    existing = _get_owned_property_row(sb, property_id, owner_id)
    if existing.get("status") == "occupied":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Occupied properties cannot be delisted while a lease is active.",
        )

    updated = (
        sb.table("properties")
        .update({"status": "delisted"})
        .eq("id", property_id)
        .execute()
    )
    row = (updated.data or [{**existing, "status": "delisted"}])[0]
    city_map, area_map, images_map = _lookup_maps(sb, [row])
    return _hydrate_summary(row, city_map, area_map, images_map)


def _expected_cloudinary_folder(owner_id: str, property_id: str) -> str:
    """Return the owner- and property-scoped Cloudinary folder prefix."""
    return f"rentillect/properties/{owner_id}/{property_id}"


def create_cloudinary_upload_signature(
    sb: Client,
    property_id: str,
    owner_id: str,
) -> CloudinaryUploadSignatureOut:
    """Issue a signed Cloudinary upload payload scoped strictly to this listing."""
    _get_owned_property_row(sb, property_id, owner_id)
    settings = get_settings()
    if not (
        settings.cloudinary_cloud_name
        and settings.cloudinary_api_key
        and settings.cloudinary_api_secret
        and "<cloud-name>" not in settings.cloudinary_cloud_name
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cloudinary signed uploads are not configured on the server.",
        )

    import cloudinary.utils

    folder = _expected_cloudinary_folder(owner_id, property_id)
    timestamp = int(time.time())
    signature = cloudinary.utils.api_sign_request(
        {"folder": folder, "timestamp": timestamp},
        settings.cloudinary_api_secret,
    )
    return CloudinaryUploadSignatureOut(
        cloud_name=settings.cloudinary_cloud_name,
        api_key=settings.cloudinary_api_key,
        timestamp=timestamp,
        signature=signature,
        folder=folder,
        upload_url=f"https://api.cloudinary.com/v1_1/{settings.cloudinary_cloud_name}/image/upload",
    )


def add_property_image(
    sb: Client,
    property_id: str,
    owner_id: str,
    payload: PropertyImageCreate,
) -> PropertyImageOut:
    """Attach a Cloudinary photo to an owned property (first image defaults `is_cover=True`)."""
    _get_owned_property_row(sb, property_id, owner_id)

    settings = get_settings()
    if (
        settings.cloudinary_cloud_name
        and "<cloud-name>" not in settings.cloudinary_cloud_name
    ):
        expected_url_prefix = f"https://res.cloudinary.com/{settings.cloudinary_cloud_name}/"
        if not payload.cloudinary_url.startswith(expected_url_prefix):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="cloudinary_url must belong to the configured Rentillect Cloudinary account.",
            )

    expected_prefix = f"{_expected_cloudinary_folder(owner_id, property_id)}/"
    if not payload.cloudinary_public_id.startswith(expected_prefix):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Image asset must be uploaded into this property's authorized Cloudinary folder.",
        )

    duplicate_rows = (
        sb.table("property_images")
        .select("id")
        .eq("cloudinary_public_id", payload.cloudinary_public_id)
        .limit(1)
        .execute()
    ).data or []
    if duplicate_rows:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This Cloudinary image asset is already attached to a listing.",
        )

    existing_imgs = (
        sb.table("property_images")
        .select("id,is_cover")
        .eq("property_id", property_id)
        .execute()
    ).data or []

    # First uploaded image defaults to cover unless explicitly set to False
    is_cover = payload.is_cover if payload.is_cover is not None else (len(existing_imgs) == 0)

    if is_cover and existing_imgs:
        sb.table("property_images").update({"is_cover": False}).eq("property_id", property_id).execute()

    record = {
        "property_id": property_id,
        "cloudinary_url": payload.cloudinary_url,
        "cloudinary_public_id": payload.cloudinary_public_id,
        "is_cover": is_cover,
        "display_order": payload.display_order if payload.display_order else len(existing_imgs),
    }
    try:
        inserted = sb.table("property_images").insert(record).execute()
    except Exception as exc:
        msg = str(exc).lower()
        if "23505" in msg or "duplicate" in msg or "unique" in msg:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This Cloudinary image asset is already attached to a listing.",
            ) from exc
        raise
    if not inserted.data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to save property image.",
        )
    return PropertyImageOut.model_validate(inserted.data[0])


def _destroy_cloudinary_asset(public_id: str) -> None:
    """Delete an image from Cloudinary when credentials are configured."""
    settings = get_settings()
    if not (
        settings.cloudinary_cloud_name
        and settings.cloudinary_api_key
        and settings.cloudinary_api_secret
        and "<cloud-name>" not in settings.cloudinary_cloud_name
    ):
        return

    import cloudinary
    import cloudinary.uploader

    cloudinary.config(
        cloud_name=settings.cloudinary_cloud_name,
        api_key=settings.cloudinary_api_key,
        api_secret=settings.cloudinary_api_secret,
        secure=True,
    )
    cloudinary.uploader.destroy(public_id, invalidate=True)


def delete_property_image(
    sb: Client,
    property_id: str,
    img_id: str,
    owner_id: str,
) -> dict[str, Any]:
    """Delete a property photo from both Cloudinary and `property_images`."""
    _get_owned_property_row(sb, property_id, owner_id)

    img_res = (
        sb.table("property_images")
        .select("*")
        .eq("id", img_id)
        .eq("property_id", property_id)
        .limit(1)
        .execute()
    )
    if not img_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property image not found.",
        )

    img = img_res.data[0]
    public_id = str(img["cloudinary_public_id"])
    expected_prefix = f"{_expected_cloudinary_folder(owner_id, property_id)}/"

    # Defense-in-depth: never destroy a Cloudinary asset referenced by another listing
    shared_refs = (
        sb.table("property_images")
        .select("id,property_id")
        .eq("cloudinary_public_id", public_id)
        .execute()
    ).data or []
    referenced_elsewhere = any(str(r.get("property_id")) != str(property_id) for r in shared_refs)

    if not referenced_elsewhere and (
        public_id.startswith(expected_prefix) or len(shared_refs) <= 1
    ):
        try:
            _destroy_cloudinary_asset(public_id)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to delete image from Cloudinary storage.",
            ) from exc

    sb.table("property_images").delete().eq("id", img_id).eq("property_id", property_id).execute()

    # Promote next remaining photo to cover if we just removed the cover image
    if img.get("is_cover"):
        remaining = (
            sb.table("property_images")
            .select("id")
            .eq("property_id", property_id)
            .order("display_order")
            .limit(1)
            .execute()
        ).data or []
        if remaining:
            sb.table("property_images").update({"is_cover": True}).eq("id", remaining[0]["id"]).execute()

    return {"deleted": True, "id": img_id}
