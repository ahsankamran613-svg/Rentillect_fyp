"""
Rentillect — Server-Side Magic-Byte File Validation Utility

Detects real file types from binary magic bytes (`%PDF`, PNG, JPEG, WebP) so
callers cannot bypass upload restrictions with spoofed extensions or forged
`Content-Type` headers (e.g. HTML/SVG disguised as `.pdf` or `.jpg`).

Always returns the canonical MIME type and canonical file extension derived
strictly from the verified binary signature.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import HTTPException, status

PDF_ONLY_MIMES: frozenset[str] = frozenset({"application/pdf"})
IMAGE_ONLY_MIMES: frozenset[str] = frozenset({"image/png", "image/jpeg", "image/webp"})
PDF_AND_IMAGE_MIMES: frozenset[str] = PDF_ONLY_MIMES | IMAGE_ONLY_MIMES

_MIME_ALLOWED_EXTENSIONS: dict[str, frozenset[str]] = {
    "application/pdf": frozenset({".pdf"}),
    "image/png": frozenset({".png"}),
    "image/jpeg": frozenset({".jpg", ".jpeg"}),
    "image/webp": frozenset({".webp"}),
}

_MIME_LABELS: dict[str, str] = {
    "application/pdf": "PDF",
    "image/png": "PNG",
    "image/jpeg": "JPG",
    "image/webp": "WebP",
}


def detect_mime_from_bytes(file_bytes: bytes) -> tuple[str, str] | None:
    """Return `(canonical_mime, canonical_extension)` from binary magic bytes, or `None`."""
    if not file_bytes:
        return None
    if file_bytes[:4] == b"%PDF":
        return "application/pdf", ".pdf"
    if file_bytes[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png", ".png"
    if file_bytes[:3] == b"\xff\xd8\xff":
        return "image/jpeg", ".jpg"
    if len(file_bytes) >= 12 and file_bytes[:4] == b"RIFF" and file_bytes[8:12] == b"WEBP":
        return "image/webp", ".webp"
    return None


def validate_uploaded_file(
    file_bytes: bytes,
    *,
    filename: str | None,
    allowed_mimes: frozenset[str],
    max_bytes: int,
    label: str = "Uploaded file",
) -> tuple[str, str]:
    """Validate file size, magic bytes, and filename extension consistency.

    Returns `(canonical_mime, canonical_ext)` derived exclusively from magic bytes.
    Raises HTTP 400 (empty), 413 (too large), or 422 (invalid/mismatched type).
    """
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{label} is empty.",
        )

    if len(file_bytes) > max_bytes:
        mb = max(1, max_bytes // (1024 * 1024))
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"{label} exceeds the {mb} MB size limit.",
        )

    accepted_str = ", ".join(
        _MIME_LABELS[m] for m in ("application/pdf", "image/png", "image/jpeg", "image/webp")
        if m in allowed_mimes
    )

    detected = detect_mime_from_bytes(file_bytes)
    if detected is None or detected[0] not in allowed_mimes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unsupported or invalid file content. Upload a valid {accepted_str} file.",
        )

    canonical_mime, canonical_ext = detected
    ext = Path(filename or "").suffix.lower()
    if ext:
        allowed_exts_for_mime = _MIME_ALLOWED_EXTENSIONS.get(canonical_mime, frozenset())
        if ext not in allowed_exts_for_mime:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"File extension '{ext}' does not match the file content "
                    f"({accepted_str} expected)."
                ),
            )

    return canonical_mime, canonical_ext
