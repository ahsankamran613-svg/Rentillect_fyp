"""
Rentillect — Backend Configuration (Phase 0 / Core Infrastructure)

Centralizes typed environment variable loading via `pydantic-settings`.
All secrets stay in `backend/.env` (gitignored) and are exposed through
the cached `get_settings()` accessor.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """Application settings loaded from `backend/.env` and process env."""

    model_config = SettingsConfigDict(
        env_file=_BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "development"
    cors_origins: str = "http://localhost:3000"

    # Supabase
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""

    # Google Gemini (google-genai SDK) with ordered model fallback chain
    gemini_api_key: str = ""
    # Optional dedicated API key for Vision OCR (CNIC verification & scanned stamp-paper PDFs)
    gemini_ocr_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_fallback_models: str = "gemini-3.1-flash-lite,gemini-3.5-flash"

    # Modal.com 2-Stage Legal ML Microservice
    modal_ml_url: str = ""
    modal_api_secret: str = ""

    # Cloudinary (Public Property Photos)
    cloudinary_cloud_name: str = ""
    cloudinary_api_key: str = ""
    cloudinary_api_secret: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS_ORIGINS into a clean list of origins."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def gemini_model_chain(self) -> list[str]:
        """Return deduplicated ordered Gemini models: primary followed by fallbacks."""
        candidates = [self.gemini_model.strip()] + [
            m.strip() for m in self.gemini_fallback_models.split(",") if m.strip()
        ]
        seen: set[str] = set()
        ordered: list[str] = []
        for model_name in candidates:
            if model_name and model_name not in seen:
                seen.add(model_name)
                ordered.append(model_name)
        return ordered

    @property
    def has_supabase_credentials(self) -> bool:
        """Return True when real Supabase URL and service-role key are configured."""
        return (
            bool(self.supabase_url)
            and bool(self.supabase_service_role_key)
            and "<project>" not in self.supabase_url
            and "<service-role-key>" not in self.supabase_service_role_key
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a singleton `Settings` instance."""
    return Settings()
