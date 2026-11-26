"""
Rentillect — Property & Location Pydantic Models (Phase 2 / Module 2)

Defines typed request/response schemas for Pakistani cities, areas, legal
jurisdictions (including Cantonment auto-routing), property CRUD, search
filters, and Cloudinary property images.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

LegalJurisdiction = Literal[
    "punjab",
    "sindh",
    "islamabad",
    "kpk",
    "balochistan",
    "cantonment",
    "federal",
]

PropertyType = Literal[
    "upper_portion",
    "lower_portion",
    "full_house",
    "apartment",
    "annex",
    "hostel_room",
    "commercial",
]

PropertyStatus = Literal["draft", "active", "occupied", "delisted"]
AreaUnit = Literal["marla", "kanal", "sq_yards", "sq_ft"]
OccupancyPreference = Literal["any", "family_only", "bachelors_only", "female_only"]
ElectricityMeterType = Literal["separate", "shared", "none"]
MeterType = Literal["separate", "shared", "lpg_cylinder", "none"]


class CityOut(BaseModel):
    """Pakistani city lookup record with MapLibre GL camera center."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    province: str
    center_lat: float
    center_lng: float


class AreaOut(BaseModel):
    """City sector/locality with its authoritative Pakistani legal jurisdiction."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    city_id: int
    name: str
    jurisdiction: LegalJurisdiction
    center_lat: float | None = None
    center_lng: float | None = None


class PropertyImageCreate(BaseModel):
    """Payload saved after the client uploads a listing photo to Cloudinary."""

    cloudinary_url: str = Field(..., min_length=8, max_length=2000)
    cloudinary_public_id: str = Field(..., min_length=1, max_length=255)
    is_cover: bool | None = None
    display_order: int = Field(default=0, ge=0, le=100)

    @field_validator("cloudinary_url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.startswith("https://res.cloudinary.com/"):
            raise ValueError(
                "cloudinary_url must be a valid HTTPS URL hosted on res.cloudinary.com."
            )
        return cleaned

    @field_validator("cloudinary_public_id")
    @classmethod
    def validate_public_id(cls, value: str) -> str:
        cleaned = value.strip().lstrip("/")
        if not cleaned or ".." in cleaned:
            raise ValueError("cloudinary_public_id is invalid.")
        return cleaned


class CloudinaryUploadSignatureOut(BaseModel):
    """Short-lived backend-signed Cloudinary upload parameters scoped to one listing."""

    cloud_name: str
    api_key: str
    timestamp: int
    signature: str
    folder: str
    upload_url: str


class PropertyImageOut(BaseModel):
    """Public property photo record stored in `property_images`."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    property_id: str
    cloudinary_url: str
    cloudinary_public_id: str
    is_cover: bool = False
    display_order: int = 0
    created_at: datetime | None = None


class PropertyCreateRequest(BaseModel):
    """Payload to create a new Pakistani rental listing.

    Note: Any client-supplied `jurisdiction` field is ignored by Pydantic
    (`extra='ignore'`) and always derived server-side from `areas.jurisdiction`.
    """

    model_config = ConfigDict(extra="ignore")

    title: str = Field(..., min_length=5, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    property_type: PropertyType
    status: Literal["draft", "active"] = "active"

    city_id: int = Field(..., gt=0)
    area_id: int = Field(..., gt=0)
    street_address: str | None = Field(default=None, max_length=500)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)

    area_size: float = Field(..., gt=0, le=100000)
    area_unit: AreaUnit = "marla"
    rent_amount: float = Field(..., gt=0, le=100000000)
    security_deposit_months: int = Field(default=2, ge=0, le=12)
    advance_rent_months: int = Field(default=1, ge=0, le=12)
    society_maintenance_fee: float = Field(default=0, ge=0, le=10000000)

    bedrooms: int = Field(default=1, ge=0, le=30)
    bathrooms: int = Field(default=1, ge=0, le=30)
    is_furnished: bool = False
    occupancy_preference: OccupancyPreference = "any"
    electricity_meter: ElectricityMeterType = "separate"
    gas_meter: MeterType = "separate"
    amenities: list[str] = Field(default_factory=list)
    available_from: date | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError("Title must be at least 5 characters.")
        return cleaned

    @field_validator("amenities")
    @classmethod
    def clean_amenities(cls, value: list[str]) -> list[str]:
        seen: set[str] = set()
        cleaned: list[str] = []
        for item in value:
            slug = item.strip().lower()
            if slug and slug not in seen:
                seen.add(slug)
                cleaned.append(slug)
        return cleaned


class PropertyUpdateRequest(BaseModel):
    """Partial update payload for an existing landlord property listing.

    Client-supplied `jurisdiction` is ignored; changing `area_id` automatically
    re-syncs `properties.jurisdiction` on the server.
    """

    model_config = ConfigDict(extra="ignore")

    title: str | None = Field(default=None, min_length=5, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    property_type: PropertyType | None = None
    status: Literal["draft", "active", "delisted"] | None = None

    city_id: int | None = Field(default=None, gt=0)
    area_id: int | None = Field(default=None, gt=0)
    street_address: str | None = Field(default=None, max_length=500)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)

    area_size: float | None = Field(default=None, gt=0, le=100000)
    area_unit: AreaUnit | None = None
    rent_amount: float | None = Field(default=None, gt=0, le=100000000)
    security_deposit_months: int | None = Field(default=None, ge=0, le=12)
    advance_rent_months: int | None = Field(default=None, ge=0, le=12)
    society_maintenance_fee: float | None = Field(default=None, ge=0, le=10000000)

    bedrooms: int | None = Field(default=None, ge=0, le=30)
    bathrooms: int | None = Field(default=None, ge=0, le=30)
    is_furnished: bool | None = None
    occupancy_preference: OccupancyPreference | None = None
    electricity_meter: ElectricityMeterType | None = None
    gas_meter: MeterType | None = None
    amenities: list[str] | None = None
    available_from: date | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError("Title must be at least 5 characters.")
        return cleaned

    @field_validator("amenities")
    @classmethod
    def clean_amenities(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        seen: set[str] = set()
        cleaned: list[str] = []
        for item in value:
            slug = item.strip().lower()
            if slug and slug not in seen:
                seen.add(slug)
                cleaned.append(slug)
        return cleaned


class PropertyOwnerSummary(BaseModel):
    """Minimal public landlord contact metadata shown on property detail pages."""

    id: str
    full_name: str
    phone: str | None = None


class PropertySummaryOut(BaseModel):
    """Property listing summary returned in public search and landlord inventory."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_id: str
    title: str
    description: str | None = None
    property_type: PropertyType
    status: PropertyStatus

    city_id: int
    city_name: str | None = None
    area_id: int
    area_name: str | None = None
    jurisdiction: LegalJurisdiction
    street_address: str | None = None
    latitude: float | None = None
    longitude: float | None = None

    area_size: float
    area_unit: AreaUnit
    rent_amount: float
    security_deposit_months: int
    advance_rent_months: int
    society_maintenance_fee: float = 0.0

    bedrooms: int
    bathrooms: int
    is_furnished: bool
    occupancy_preference: OccupancyPreference
    electricity_meter: MeterType
    gas_meter: MeterType
    amenities: list[str] = Field(default_factory=list)
    available_from: date | None = None

    cover_image_url: str | None = None
    images_count: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None


class PropertyDetailOut(PropertySummaryOut):
    """Full property dossier returned by `GET /api/v1/properties/{id}`."""

    images: list[PropertyImageOut] = Field(default_factory=list)
    owner: PropertyOwnerSummary | None = None


class PropertyMapPinOut(BaseModel):
    """Lightweight coordinate + rent record for WebGL clustered discovery map."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    latitude: float
    longitude: float
    rent_amount: float


class PropertyListResponse(BaseModel):
    """Paginated response wrapper for `GET /api/v1/properties`."""

    items: list[PropertySummaryOut]
    total: int
    page: int
    page_size: int
    total_pages: int
