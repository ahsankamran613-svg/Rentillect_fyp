"""
Rentillect — Synthetic Demo Specimen Document Renderers (Modules 4 & 7)

Generates realistic-looking, 100% synthetic `DEMO SPECIMEN` Smart ID cards
(front, back, and OpenCV-flagged blurry/glared variants) and Raast Instant
Payment mobile banking receipts for seeded evaluation personas.

Safety & Privacy Design:
- Uses purely procedural geometric guilloché patterns, vector EMV chip art,
  stylized illustrated avatars, and synthetic QR blocks.
- Never embeds any real user photograph, real NADRA scan, official government
  seal, or real personal identity information.
- Clearly marked `DEMO SPECIMEN` so test assets can never be confused with
  government-issued identity documents.
"""

from __future__ import annotations

import hashlib
import io
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# Cross-platform TrueType font search paths (Windows + Linux/macOS)
_FONT_REGULAR_CANDIDATES = [
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]
_FONT_BOLD_CANDIDATES = [
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]
_FONT_MONO_CANDIDATES = [
    "C:/Windows/Fonts/consolab.ttf",
    "C:/Windows/Fonts/consola.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
]


def _load_font(size: int, *, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = _FONT_MONO_CANDIDATES if mono else (_FONT_BOLD_CANDIDATES if bold else _FONT_REGULAR_CANDIDATES)
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _build_guilloche_card_base(width: int = 1000, height: int = 630, margin: int = 16) -> Image.Image:
    """Create a laminated pastel-mint/sky plastic Smart ID base with procedural wave guilloché."""
    # Dark Civic Navy backdrop so rounded plastic corners look like a real scanned card
    canvas = Image.new("RGBA", (width, height), (19, 33, 60, 255))

    cw = width - 2 * margin
    ch = height - 2 * margin

    # Soft horizontal + vertical pastel mint/celadon/ice-blue gradient
    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
    nx = xx / max(cw - 1, 1)
    ny = yy / max(ch - 1, 1)

    r = 235 + 11 * (1 - nx) - 8 * ny
    g = 246 + 4 * np.sin(nx * math.pi) - 5 * ny
    b = 240 + 12 * nx - 4 * ny

    # Procedural fine multi-frequency guilloché wave bands (sage-mint & sky-teal)
    wave1 = np.sin((ny * 26.0 + 0.35 * np.sin(nx * 10.0)) * math.pi)
    wave2 = np.cos((nx * 18.0 - 0.25 * np.cos(ny * 14.0)) * math.pi)
    # Elliptical security rosette centered behind data fields
    dx = (nx - 0.44) * 1.45
    dy = (ny - 0.56) * 1.15
    rad = np.sqrt(dx * dx + dy * dy)
    theta = np.arctan2(dy, dx)
    rosette = np.sin((rad * 34.0 + 0.16 * np.sin(theta * 12.0)) * math.pi)
    rosette_mask = np.clip(1.0 - rad * 1.75, 0.0, 1.0)

    # Secondary right-side subtle wave ribbon
    dx2 = (nx - 0.80) * 1.3
    dy2 = (ny - 0.72) * 1.3
    rad2 = np.sqrt(dx2 * dx2 + dy2 * dy2)
    rosette2 = np.sin(rad2 * 28.0 * math.pi) * np.clip(1.0 - rad2 * 1.9, 0.0, 1.0)

    pattern = (
        0.35 * np.exp(-((wave1) ** 2) / 0.06)
        + 0.20 * np.exp(-((wave2) ** 2) / 0.05)
        + 0.70 * rosette_mask * np.exp(-((rosette) ** 2) / 0.08)
        + 0.45 * np.exp(-((rosette2) ** 2) / 0.07) * (rad2 < 0.55)
    )

    # Blend subtle emerald/teal security tint into base card
    r = np.clip(r - pattern * 26.0, 175, 252)
    g = np.clip(g - pattern * 9.0, 195, 254)
    b = np.clip(b - pattern * 15.0, 185, 253)

    # Subtle golden-warm accent glow near top-right corner
    gold_glow = np.exp(-(((nx - 0.92) ** 2) / 0.08 + ((ny - 0.12) ** 2) / 0.12))
    r = np.clip(r + gold_glow * 12.0, 0, 255)
    g = np.clip(g + gold_glow * 5.0, 0, 255)
    b = np.clip(b - gold_glow * 16.0, 0, 255)

    card_rgb = np.stack([r, g, b], axis=-1).astype(np.uint8)
    card_img = Image.fromarray(card_rgb, mode="RGB").convert("RGBA")

    # Subtle top-edge sheen & inner hairline border
    cdraw = ImageDraw.Draw(card_img, "RGBA")
    cdraw.rounded_rectangle(
        (2, 2, cw - 3, ch - 3),
        radius=26,
        outline=(155, 192, 176, 175),
        width=2,
    )

    # Rounded mask for plastic card corners
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, cw - 1, ch - 1), radius=28, fill=255)

    # Soft drop shadow under card
    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (margin + 2, margin + 4, width - margin + 2, height - margin + 4),
        radius=28,
        fill=(5, 10, 22, 150),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=6))
    canvas = Image.alpha_composite(canvas, shadow)
    canvas.paste(card_img, (margin, margin), mask)
    return canvas


def _draw_emv_chip(draw: ImageDraw.ImageDraw, x: int, y: int, w: int = 122, h: int = 92) -> None:
    """Draw a brushed metallic gold EMV smart-card contact chip."""
    # Multi-band brushed gold fill
    for row in range(h):
        t = row / max(h - 1, 1)
        wave = 0.5 + 0.5 * math.sin(t * math.pi * 1.4 + 0.4)
        cr = int(196 + 44 * wave)
        cg = int(156 + 48 * wave)
        cb = int(70 + 48 * wave)
        draw.line([(x + 6, y + row), (x + w - 6, y + row)], fill=(cr, cg, cb, 255))

    # Rounded outer metallic bezel
    draw.rounded_rectangle((x, y, x + w, y + h), radius=14, outline=(112, 86, 36, 255), width=2)
    draw.rounded_rectangle((x + 2, y + 2, x + w - 2, y + h - 2), radius=12, outline=(250, 236, 185, 190), width=1)

    # Classic 6-pad EMV contact traces
    trace = (104, 79, 32, 220)
    cx = x + w // 2
    cy = y + h // 2
    pad_w = w // 3
    draw.line([(x + pad_w, y + 4), (x + pad_w, y + h - 4)], fill=trace, width=2)
    draw.line([(x + w - pad_w, y + 4), (x + w - pad_w, y + h - 4)], fill=trace, width=2)
    draw.line([(x + 4, y + h // 3), (x + pad_w, y + h // 3)], fill=trace, width=2)
    draw.line([(x + 4, y + (2 * h) // 3), (x + pad_w, y + (2 * h) // 3)], fill=trace, width=2)
    draw.line([(x + w - pad_w, y + h // 3), (x + w - 4, y + h // 3)], fill=trace, width=2)
    draw.line([(x + w - pad_w, y + (2 * h) // 3), (x + w - 4, y + (2 * h) // 3)], fill=trace, width=2)
    # Center contact island
    draw.rounded_rectangle((cx - 17, cy - 16, cx + 17, cy + 16), radius=6, outline=trace, width=2)


def _draw_synthetic_portrait(
    base: Image.Image,
    x: int,
    y: int,
    w: int = 196,
    h: int = 236,
    *,
    gender: str = "M",
    seed_key: str = "demo",
) -> None:
    """Draw a clean, minimalist blank default-profile person silhouette (Facebook-style placeholder)."""
    _ = (gender, seed_key)  # Uniform neutral placeholder silhouette across all specimen personas

    # Render at 2x resolution and downsample with LANCZOS for razor-sharp anti-aliased curves
    sw, sh = w * 2, h * 2
    portrait = Image.new("RGBA", (sw, sh), (206, 215, 224, 255))
    pdraw = ImageDraw.Draw(portrait, "RGBA")

    # Subtle neutral cool-gray gradient background (like a blank default profile photo)
    for row in range(sh):
        t = row / max(sh - 1, 1)
        r = int(214 - 16 * t)
        g = int(222 - 15 * t)
        b = int(230 - 14 * t)
        pdraw.line([(0, row), (sw, row)], fill=(r, g, b, 255))

    cx = sw // 2
    white = (255, 255, 255, 250)

    # Clean white head circle
    head_r = 76
    head_cy = 166
    pdraw.ellipse(
        (cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r),
        fill=white,
    )

    # Clean smooth white shoulders/bust arch (classic default profile placeholder)
    pdraw.ellipse(
        (cx - 162, 276, cx + 162, sh + 150),
        fill=white,
    )

    portrait = portrait.resize((w, h), Image.Resampling.LANCZOS)

    # Crisp subtle border + rounded corners
    bdraw = ImageDraw.Draw(portrait, "RGBA")
    bdraw.rounded_rectangle((0, 0, w - 1, h - 1), radius=10, outline=(156, 178, 174, 210), width=2)
    pmask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(pmask).rounded_rectangle((0, 0, w - 1, h - 1), radius=10, fill=255)
    base.paste(portrait, (x, y), pmask)


def _draw_synthetic_qr(draw: ImageDraw.ImageDraw, x: int, y: int, size: int = 186, seed_key: str = "demo") -> None:
    """Draw a crisp deterministic synthetic QR matrix block (25x25 modules)."""
    draw.rounded_rectangle((x - 14, y - 14, x + size + 14, y + size + 14), radius=10, fill=(255, 255, 255, 245))
    n = 25
    cell = size // n
    ox = x + (size - cell * n) // 2
    oy = y + (size - cell * n) // 2

    def _finder(r0: int, c0: int) -> None:
        for r in range(7):
            for c in range(7):
                on = r in (0, 6) or c in (0, 6) or (2 <= r <= 4 and 2 <= c <= 4)
                if on:
                    draw.rectangle(
                        (ox + (c0 + c) * cell, oy + (r0 + r) * cell, ox + (c0 + c + 1) * cell - 1, oy + (r0 + r + 1) * cell - 1),
                        fill=(20, 30, 44, 255),
                    )

    _finder(0, 0)
    _finder(0, n - 7)
    _finder(n - 7, 0)

    # Deterministic pseudo-random data modules
    bits = hashlib.sha512(seed_key.encode("utf-8")).digest() * 4
    idx = 0
    for r in range(n):
        for c in range(n):
            in_tl = r < 8 and c < 8
            in_tr = r < 8 and c >= n - 8
            in_bl = r >= n - 8 and c < 8
            if in_tl or in_tr or in_bl:
                continue
            byte_val = bits[idx // 8]
            if (byte_val >> (idx % 8)) & 1:
                draw.rectangle(
                    (ox + c * cell, oy + r * cell, ox + (c + 1) * cell - 1, oy + (r + 1) * cell - 1),
                    fill=(24, 34, 48, 255),
                )
            idx += 1


def _draw_specimen_watermark(base: Image.Image, label: str = "DEMO SPECIMEN  ·  RENTILLECT") -> Image.Image:
    """Stamp a clear, subtle diagonal watermark so synthetic cards are unmistakably test samples."""
    wm = Image.new("RGBA", base.size, (0, 0, 0, 0))
    wdraw = ImageDraw.Draw(wm, "RGBA")
    font = _load_font(34, bold=True)
    bbox = wdraw.textbbox((0, 0), label, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    txt = Image.new("RGBA", (tw + 30, th + 20), (0, 0, 0, 0))
    ImageDraw.Draw(txt, "RGBA").text((15, 8), label, font=font, fill=(15, 92, 74, 44))
    rot = txt.rotate(18, expand=True, resample=Image.BICUBIC)
    rx = (base.width - rot.width) // 2
    ry = (base.height - rot.height) // 2 + 12
    wm.paste(rot, (rx, ry), rot)
    return Image.alpha_composite(base, wm)


def _apply_blur_and_glare(img_rgb: np.ndarray) -> np.ndarray:
    """Apply realistic camera defocus blur and glossy smart-card flash glare (for OpenCV-flagged demos)."""
    blurred = cv2.GaussianBlur(img_rgb, (17, 17), 0)
    h, w, _ = blurred.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    # Diagonal glossy plastic flash reflection hotspot
    nx = (xx - w * 0.62) / (w * 0.24)
    ny = (yy - h * 0.44) / (h * 0.20)
    rot_x = nx * 0.84 + ny * 0.54
    rot_y = -nx * 0.54 + ny * 0.84
    glare = np.exp(-(rot_x * rot_x * 1.4 + rot_y * rot_y * 3.8)) * 0.72
    glare = np.clip(glare, 0.0, 0.78)[..., None]

    out = blurred.astype(np.float32) * (1.0 - glare) + 255.0 * glare
    return np.clip(out, 0, 255).astype(np.uint8)


def _encode_png(pil_img: Image.Image, *, blurry: bool = False) -> bytes:
    rgb = np.array(pil_img.convert("RGB"))
    if blurry:
        rgb = _apply_blur_and_glare(rgb)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    ok, buf = cv2.imencode(".png", bgr, [cv2.IMWRITE_PNG_COMPRESSION, 6])
    if not ok:
        raise RuntimeError("Failed to encode PNG bytes")
    return buf.tobytes()


def render_smart_id_front_png(
    *,
    full_name: str,
    father_name: str,
    cnic: str,
    dob: str,
    expiry: str,
    gender: str = "M",
    issue_date: str | None = None,
    blurry: bool = False,
) -> bytes:
    """Render a realistic 1000x630 synthetic Pakistani Smart ID Card (Front — DEMO SPECIMEN)."""
    card = _build_guilloche_card_base(1000, 630, margin=16)
    draw = ImageDraw.Draw(card, "RGBA")

    # Top header strip: synthetic geometric emblem + PAKISTAN + Smart ID Specimen + emerald badge
    # Synthetic geometric shield emblem (top-left — NOT official state emblem)
    ex, ey = 90, 56
    draw.ellipse((ex - 30, ey - 10, ex + 30, ey + 50), outline=(45, 95, 82, 185), width=3)
    draw.polygon([(ex, ey - 2), (ex + 18, ey + 18), (ex, ey + 40), (ex - 18, ey + 18)], fill=(45, 118, 96, 110), outline=(36, 90, 76, 200))
    draw.ellipse((ex - 7, ey + 11, ex + 7, ey + 25), fill=(255, 255, 255, 220))

    f_country = _load_font(38, bold=True)
    f_card_title = _load_font(22, bold=True)
    f_sub = _load_font(13, bold=True)
    f_label = _load_font(15, bold=False)
    f_val_lg = _load_font(26, bold=True)
    f_val_md = _load_font(23, bold=True)
    f_val_mono = _load_font(22, mono=True)
    f_tiny = _load_font(13, bold=False)

    draw.text((178, 42), "PAKISTAN", font=f_country, fill=(24, 42, 64, 245))
    draw.text((388, 52), "Smart Identity Card", font=f_card_title, fill=(36, 56, 74, 230))
    draw.text((180, 86), "RENTILLECT SYNTHETIC EVALUATION SPECIMEN", font=f_sub, fill=(46, 102, 86, 215))

    # Top-right emerald SPECIMEN pill badge
    draw.rounded_rectangle((814, 44, 944, 88), radius=8, fill=(15, 118, 110, 235))
    draw.text((834, 57), "SPECIMEN", font=_load_font(16, bold=True), fill=(255, 255, 255, 250))

    # Subtle header divider line
    draw.line([(48, 112), (952, 112)], fill=(122, 166, 152, 115), width=1)

    # Left column: Metallic Gold EMV Chip + Ghost Security Oval
    _draw_emv_chip(draw, 84, 210, 122, 92)

    # Translucent oval security ghost window
    draw.ellipse((56, 378, 228, 496), fill=(224, 234, 232, 160), outline=(170, 196, 188, 170), width=2)
    draw.ellipse((124, 404, 160, 440), fill=(176, 192, 190, 130))
    draw.pieslice((100, 440, 184, 514), start=180, end=360, fill=(176, 192, 190, 120))
    serial_num = str(int(hashlib.md5(cnic.encode()).hexdigest()[:5], 16) % 90000 + 10000)
    draw.text((92, 434), serial_num, font=_load_font(22, mono=True), fill=(128, 142, 146, 145))

    # Center column: Identity Data Grid
    col_x = 266
    col2_x = 510
    ink = (22, 32, 48, 250)
    muted = (78, 96, 108, 235)
    rule = (118, 152, 142, 155)

    # Name
    draw.text((col_x, 128), "Name", font=f_label, fill=muted)
    draw.text((col_x, 150), full_name, font=f_val_lg, fill=ink)
    draw.line([(col_x, 192), (700, 192)], fill=rule, width=1)

    # Father / Husband Name
    draw.text((col_x, 204), "Father / Husband Name", font=f_label, fill=muted)
    draw.text((col_x, 226), father_name, font=f_val_md, fill=ink)
    draw.line([(col_x, 270), (700, 270)], fill=rule, width=1)

    # Gender | Country of Stay
    draw.text((col_x, 282), "Gender", font=f_label, fill=muted)
    draw.text((col_x, 304), gender, font=f_val_md, fill=ink)
    draw.line([(col_x + 114, 280), (col_x + 114, 340)], fill=rule, width=1)
    draw.text((col_x + 132, 282), "Country of Stay", font=f_label, fill=muted)
    draw.text((col_x + 132, 304), "Pakistan", font=f_val_md, fill=ink)
    draw.line([(col_x, 344), (700, 344)], fill=rule, width=1)

    # Identity Number | Date of Birth
    draw.text((col_x, 356), "Identity Number", font=f_label, fill=muted)
    draw.text((col_x, 380), cnic, font=f_val_mono, fill=ink)
    draw.line([(col2_x - 16, 354), (col2_x - 16, 514)], fill=rule, width=1)
    draw.text((col2_x, 356), "Date of Birth", font=f_label, fill=muted)
    draw.text((col2_x, 380), dob.replace("-", "."), font=f_val_mono, fill=ink)
    draw.line([(col_x, 426), (700, 426)], fill=rule, width=1)

    # Date of Issue | Date of Expiry
    if not issue_date:
        # Derive 10 years before expiry if formatted DD-MM-YYYY or YYYY-MM-DD
        parts = expiry.replace(".", "-").split("-")
        if len(parts) == 3 and len(parts[2]) == 4 and parts[2].isdigit():
            issue_date = f"{parts[0]}.{parts[1]}.{int(parts[2]) - 10}"
        elif len(parts) == 3 and len(parts[0]) == 4 and parts[0].isdigit():
            issue_date = f"{parts[2]}.{parts[1]}.{int(parts[0]) - 10}"
        else:
            issue_date = "14.08.2021"

    draw.text((col_x, 438), "Date of Issue", font=f_label, fill=muted)
    draw.text((col_x, 462), issue_date.replace("-", "."), font=f_val_mono, fill=ink)
    draw.text((col2_x, 438), "Date of Expiry", font=f_label, fill=muted)
    draw.text((col2_x, 462), expiry.replace("-", "."), font=f_val_mono, fill=ink)

    # Right column: Studio Portrait + Sample Calligraphic Signature
    _draw_synthetic_portrait(card, 738, 146, 196, 236, gender=gender, seed_key=f"{full_name}:{cnic}")

    # Smooth procedural calligraphic sample signature (Catmull-Rom / sine stroke)
    sig_pts = []
    phase = (int(hashlib.md5(full_name.encode()).hexdigest()[:4], 16) % 100) / 100.0
    for i in range(60):
        t = i / 59.0
        sx = 758 + t * 162 + math.sin(t * 14.0 + phase * 6.28) * 6.0
        sy = 438 - math.sin(t * 9.5 + phase * 3.14) * (15.0 * (1.0 - 0.55 * t)) - math.sin(t * 24.0) * 3.5
        sig_pts.append((sx, sy))
    draw.line(sig_pts, fill=(32, 42, 58, 215), width=2)
    draw.line([(748, 458), (928, 458)], fill=rule, width=1)
    draw.text((764, 465), "Holder's Signature (Sample)", font=f_tiny, fill=muted)

    # Subtle bottom disclaimer micro-strip
    draw.text(
        (56, 566),
        "SYNTHETIC DEMO SPECIMEN · RENTILLECT AI VERIFICATION PIPELINE · NOT A REAL GOVERNMENT ID",
        font=_load_font(12, bold=True),
        fill=(62, 104, 92, 185),
    )

    card = _draw_specimen_watermark(card)
    return _encode_png(card, blurry=blurry)


def render_smart_id_back_png(
    *,
    cnic: str,
    permanent_address: str,
    district: str,
    tehsil: str,
    blurry: bool = False,
) -> bytes:
    """Render a realistic 1000x630 synthetic Pakistani Smart ID Card (Back — DEMO SPECIMEN)."""
    card = _build_guilloche_card_base(1000, 630, margin=16)
    draw = ImageDraw.Draw(card, "RGBA")

    ink = (22, 32, 48, 250)
    muted = (74, 94, 106, 235)
    rule = (118, 152, 142, 150)

    f_hdr = _load_font(18, bold=True)
    f_label = _load_font(15, bold=True)
    f_val = _load_font(21, bold=False)
    f_mono_lg = _load_font(24, mono=True)
    f_mono_sm = _load_font(18, mono=True)

    # Top bar: Card label + bold Identity Number top-right
    draw.text((54, 48), "SMART IDENTITY CARD — ADDRESS RECORD (SPECIMEN)", font=f_hdr, fill=(32, 74, 66, 230))
    draw.text((726, 46), cnic, font=f_mono_lg, fill=ink)
    draw.line([(48, 92), (952, 92)], fill=rule, width=1)

    # Left/center address blocks (Present + Permanent + District/Tehsil)
    def _wrap_text(text: str, max_chars: int = 44) -> list[str]:
        words = text.split()
        out, cur = [], ""
        for w in words:
            if len(cur) + len(w) + 1 <= max_chars:
                cur = f"{cur} {w}".strip()
            else:
                if cur:
                    out.append(cur)
                cur = w
        if cur:
            out.append(cur)
        return out or [text]

    addr_lines = _wrap_text(permanent_address, 42)

    draw.text((58, 120), "Present Address", font=f_label, fill=muted)
    y = 146
    for ln in addr_lines[:2]:
        draw.text((58, y), ln, font=f_val, fill=ink)
        y += 30

    draw.line([(58, 224), (676, 224)], fill=rule, width=1)

    draw.text((58, 244), "Permanent Address", font=f_label, fill=muted)
    y = 270
    for ln in addr_lines[:2]:
        draw.text((58, y), ln, font=f_val, fill=ink)
        y += 30

    draw.line([(58, 348), (676, 348)], fill=rule, width=1)

    draw.text((58, 368), "District", font=f_label, fill=muted)
    draw.text((58, 392), district, font=_load_font(21, bold=True), fill=ink)
    draw.text((340, 368), "Tehsil", font=f_label, fill=muted)
    draw.text((340, 392), tehsil, font=_load_font(21, bold=True), fill=ink)

    # Right side: Synthetic QR Matrix + Serial
    _draw_synthetic_qr(draw, 736, 128, size=186, seed_key=f"qr:{cnic}:{permanent_address}")
    serial_12 = str(int(hashlib.sha256(cnic.encode()).hexdigest()[:10], 16) % 900000000000 + 100000000000)
    draw.text((754, 346), serial_12, font=f_mono_sm, fill=(36, 48, 62, 235))

    # Bottom clean white-mint specimen band (similar to real smart card bottom clean strip)
    draw.rectangle((18, 466, 982, 594), fill=(246, 250, 248, 235))
    draw.line([(18, 466), (982, 466)], fill=(154, 188, 176, 180), width=1)
    draw.text(
        (170, 514),
        "RENTILLECT SYNTHETIC DEMO SPECIMEN · NOT A GOVERNMENT DOCUMENT",
        font=_load_font(18, bold=True),
        fill=(32, 74, 66, 215),
    )

    card = _draw_specimen_watermark(card)
    return _encode_png(card, blurry=blurry)


def render_raast_slip_png(
    *,
    tx_ref: str,
    from_label: str,
    to_name: str,
    to_iban: str,
    amount_pkr: int | float,
    purpose: str,
) -> bytes:
    """Render a crisp 920x820 Pakistani Raast Instant Payment transfer receipt (DEMO)."""
    w, h = 920, 820
    img = Image.new("RGBA", (w, h), (244, 246, 249, 255))
    draw = ImageDraw.Draw(img, "RGBA")

    # Outer receipt card with soft shadow
    draw.rounded_rectangle((46, 36, w - 42, h - 32), radius=24, fill=(215, 222, 232, 160))
    draw.rounded_rectangle((42, 30, w - 46, h - 38), radius=24, fill=(255, 255, 255, 255), outline=(218, 226, 236, 255), width=2)

    # Top emerald Raast banner
    draw.rounded_rectangle((42, 30, w - 46, 198), radius=24, fill=(15, 118, 110, 255))
    draw.rectangle((42, 150, w - 46, 198), fill=(15, 118, 110, 255))

    # White success checkmark circle
    cx, cy = w // 2, 86
    draw.ellipse((cx - 28, cy - 28, cx + 28, cy + 28), fill=(255, 255, 255, 255))
    draw.line([(cx - 12, cy + 1), (cx - 3, cy + 10), (cx + 14, cy - 10)], fill=(15, 118, 110, 255), width=5, joint="curve")

    f_banner = _load_font(26, bold=True)
    f_sub = _load_font(16, bold=False)
    f_amt = _load_font(48, bold=True)
    f_pill = _load_font(15, bold=True)
    f_k = _load_font(17, bold=False)
    f_v = _load_font(18, bold=True)
    f_mono = _load_font(18, mono=True)

    title = "Raast Instant Transfer Successful"
    tb = draw.textbbox((0, 0), title, font=f_banner)
    draw.text(((w - (tb[2] - tb[0])) // 2, 126), title, font=f_banner, fill=(255, 255, 255, 255))

    sub = "State Bank of Pakistan Raast Rail · Demo Payment Proof"
    sb = draw.textbbox((0, 0), sub, font=f_sub)
    draw.text(((w - (sb[2] - sb[0])) // 2, 162), sub, font=f_sub, fill=(204, 242, 235, 240))

    # Hero PKR amount
    amt_str = f"PKR {int(round(amount_pkr)):,}.00"
    ab = draw.textbbox((0, 0), amt_str, font=f_amt)
    draw.text(((w - (ab[2] - ab[0])) // 2, 224), amt_str, font=f_amt, fill=(15, 23, 42, 255))

    # Instant settlement pill
    pill_txt = "Completed  ·  Raast Fee: PKR 0.00"
    pb = draw.textbbox((0, 0), pill_txt, font=f_pill)
    pw = (pb[2] - pb[0]) + 36
    px = (w - pw) // 2
    draw.rounded_rectangle((px, 290, px + pw, 324), radius=17, fill=(236, 250, 247, 255), outline=(153, 226, 212, 255), width=1)
    draw.text((px + 18, 298), pill_txt, font=f_pill, fill=(17, 94, 89, 255))

    # Structured receipt details ledger
    rows = [
        ("Transaction Reference", tx_ref, True),
        ("From Account", from_label, False),
        ("Beneficiary Name", to_name, False),
        ("Beneficiary IBAN", to_iban, True),
        ("Payment Purpose", purpose, False),
        ("Payment Rail", "Raast Instant P2P (IBFT / SBP)", False),
    ]

    ry = 362
    for idx, (label, val, is_mono) in enumerate(rows):
        if idx > 0:
            draw.line([(82, ry - 12), (w - 86, ry - 12)], fill=(232, 236, 242, 255), width=1)
        draw.text((84, ry), label, font=f_k, fill=(100, 116, 139, 255))
        vf = f_mono if is_mono else f_v
        vb = draw.textbbox((0, 0), val, font=vf)
        vw = vb[2] - vb[0]
        draw.text((w - 86 - vw, ry), val, font=vf, fill=(15, 23, 42, 255))
        ry += 58

    # Footer specimen notice
    draw.rounded_rectangle((82, h - 102, w - 86, h - 60), radius=10, fill=(241, 245, 249, 255))
    ft = "DEMO PAYMENT RECEIPT · GENERATED FOR RENTILLECT VERIFICATION FLOW"
    fb = draw.textbbox((0, 0), ft, font=_load_font(13, bold=True))
    draw.text(((w - (fb[2] - fb[0])) // 2, h - 88), ft, font=_load_font(13, bold=True), fill=(71, 85, 105, 230))

    return _encode_png(img, blurry=False)
