"""
Rentillect — OpenCV Document Quality Gate (Phase 3 / Module 4)

Pre-screens uploaded NADRA Smart CNIC and income-proof images *before* uploading
to private storage or spending Google Gemini Vision tokens. Rejects blurry,
flash-glared, or low-resolution captures immediately with actionable feedback.
"""

from __future__ import annotations

from app.models.verification import QualityGateResult

# Calibrated thresholds for glossy NADRA Smart CNIC cards photographed on phones
MIN_BLUR_VARIANCE: float = 80.0
MAX_GLARE_RATIO: float = 0.08
GLARE_PIXEL_THRESHOLD: int = 245
MIN_WIDTH: int = 500
MIN_HEIGHT: int = 300


def evaluate_document_quality(image_bytes: bytes) -> QualityGateResult:
    """Validate image readability via OpenCV blur, glare, and resolution checks.

    Checks enforced:
      1. Resolution: width >= 500 and height >= 300 pixels.
      2. Blur: Laplacian variance >= 80.0.
      3. Glare: fraction of blown-out pixels (gray > 245) <= 0.08 (8%).

    Returns a `QualityGateResult` describing whether the image passed and any
    actionable `quality_issues` to show the tenant before retrying capture.
    """
    if not image_bytes:
        return QualityGateResult(
            passed=False,
            blur_score=0.0,
            glare_score=0.0,
            width=0,
            height=0,
            quality_issues=["Uploaded file is empty. Please capture or select an image."],
        )

    import cv2
    import numpy as np

    buffer = np.frombuffer(image_bytes, dtype=np.uint8)
    decoded = cv2.imdecode(buffer, cv2.IMREAD_COLOR)
    if decoded is None or decoded.size == 0:
        return QualityGateResult(
            passed=False,
            blur_score=0.0,
            glare_score=0.0,
            width=0,
            height=0,
            quality_issues=[
                "File could not be read as an image. Upload a valid JPG, PNG, or WebP photo."
            ],
        )

    height, width = decoded.shape[:2]
    gray = cv2.cvtColor(decoded, cv2.COLOR_BGR2GRAY)

    # Laplacian variance quantifies high-frequency edge sharpness
    laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    # Fraction of clipped near-white pixels caused by direct flash on glossy Smart CNICs
    glare_ratio = float(np.mean(gray > GLARE_PIXEL_THRESHOLD))

    issues: list[str] = []
    if width < MIN_WIDTH or height < MIN_HEIGHT:
        issues.append(
            f"Image resolution is too low ({width}x{height}); minimum 500x300 pixels required."
        )
    if laplacian_var < MIN_BLUR_VARIANCE:
        issues.append("Image is too blurry; hold camera steady.")
    if glare_ratio > MAX_GLARE_RATIO:
        issues.append("Heavy glare detected; avoid direct flash on glossy CNIC.")

    return QualityGateResult(
        passed=len(issues) == 0,
        blur_score=round(laplacian_var, 2),
        glare_score=round(glare_ratio, 4),
        width=int(width),
        height=int(height),
        quality_issues=issues,
    )
