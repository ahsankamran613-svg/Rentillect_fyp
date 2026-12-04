/**
 * Rentillect — Cloudinary Responsive Image Transform Helper
 *
 * Injects automatic format (`f_auto`), automatic quality (`q_auto`), and
 * width/crop transforms into `res.cloudinary.com` delivery URLs so listing
 * cards and galleries serve compressed WebP/AVIF thumbnails instead of
 * multi-megabyte originals. Non-Cloudinary URLs are returned unchanged.
 */

export interface CloudinaryTransformOptions {
  width: number;
  height?: number;
  crop?: "fill" | "limit" | "fit";
}

const UPLOAD_MARKER = "/image/upload/";

export function optimizeCloudinaryUrl(
  url: string | null | undefined,
  options: CloudinaryTransformOptions
): string {
  if (!url) return "";
  if (!url.includes("res.cloudinary.com") || !url.includes(UPLOAD_MARKER)) {
    return url;
  }

  const markerIdx = url.indexOf(UPLOAD_MARKER);
  const prefix = url.slice(0, markerIdx + UPLOAD_MARKER.length);
  const rest = url.slice(markerIdx + UPLOAD_MARKER.length);

  // Skip if URL already carries explicit transform directives (e.g. `w_640,f_auto/...`)
  const firstSegment = rest.split("/", 1)[0] ?? "";
  if (
    firstSegment &&
    !firstSegment.startsWith("v") &&
    (firstSegment.includes("_") || firstSegment.includes(","))
  ) {
    return url;
  }

  const parts = ["f_auto", "q_auto", `c_${options.crop ?? "fill"}`, `w_${options.width}`];
  if (options.height) {
    parts.push(`h_${options.height}`);
  }
  return `${prefix}${parts.join(",")}/${rest}`;
}
