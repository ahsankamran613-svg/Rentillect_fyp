/**
 * Rentillect — Client-Side Upload Guard & Image Compression (Phase 8A)
 *
 * Optimizes uploads for Vercel Hobby's 4.5 MB Serverless Function request body
 * limit (`413 FUNCTION_PAYLOAD_TOO_LARGE`) without sacrificing readability for
 * OpenCV CNIC quality checks (`>= 500x300`, Laplacian variance `>= 80.0`):
 *   1. Automatically downscales and JPEG-compresses compressible photos
 *      (JPEG, PNG, WebP) via HTML Canvas (`maxDimension: 1600`, `quality: 0.85`).
 *   2. Passes PDFs and non-image files through completely untouched.
 *   3. Enforces `MAX_DIRECT_UPLOAD_BYTES = 4 MB` across single-file and
 *      multi-file multipart requests before sending to FastAPI.
 */

export const MAX_DIRECT_UPLOAD_BYTES = 4 * 1024 * 1024; // 4 MB (leaves boundary headroom below Vercel's 4.5 MB cap)

export const DEFAULT_IMAGE_COMPRESSION_OPTIONS = {
  maxDimension: 1600,
  quality: 0.85,
} as const;

export const COMPRESSIBLE_IMAGE_MIME_TYPES = new Set([
  "image/jpeg",
  "image/jpg",
  "image/png",
  "image/webp",
]);

const COMPRESSIBLE_IMAGE_EXTENSIONS = /\.(jpe?g|png|webp)$/i;
const SECONDARY_COMPRESSION_TRIGGER_BYTES = Math.round(2.5 * 1024 * 1024);

export interface ImageCompressionOptions {
  maxDimension?: number;
  quality?: number;
  /** Optional encoder hook for deterministic unit tests outside a DOM Canvas. */
  encoder?: (
    file: File,
    opts: { maxDimension: number; quality: number }
  ) => Promise<Blob | null>;
}

export interface PayloadSizeValidationResult {
  valid: boolean;
  totalBytes: number;
  maxBytes: number;
  fileCount: number;
  error: string | null;
}

/**
 * Structured client-side error thrown before hitting Vercel's 4.5 MB ceiling.
 */
export class UploadLimitError extends Error {
  totalBytes: number;
  maxBytes: number;

  constructor(message: string, totalBytes: number, maxBytes: number) {
    super(message);
    this.name = "UploadLimitError";
    this.totalBytes = totalBytes;
    this.maxBytes = maxBytes;
  }
}

/**
 * Format byte sizes into concise human-readable strings (e.g., "420 KB", "3.8 MB").
 */
export function formatFileSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  if (bytes < 1024) return `${Math.round(bytes)} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  const mb = bytes / (1024 * 1024);
  return `${mb >= 10 ? mb.toFixed(0) : mb.toFixed(1)} MB`;
}

/**
 * Determine whether a file should be passed through HTML Canvas image compression.
 * PDFs and non-raster attachments always bypass compression untouched.
 */
export function isCompressibleImageFile(
  file: Pick<File, "type" | "name">
): boolean {
  const mime = (file.type || "").trim().toLowerCase();
  if (mime === "application/pdf" || /\.pdf$/i.test(file.name)) {
    return false;
  }
  if (mime) {
    return COMPRESSIBLE_IMAGE_MIME_TYPES.has(mime);
  }
  return COMPRESSIBLE_IMAGE_EXTENSIONS.test(file.name);
}

/**
 * Compute aspect-preserving target dimensions capped at `maxDimension`.
 * Never upscales smaller images so OpenCV sharpness metrics remain authentic.
 */
export function computeScaledDimensions(
  width: number,
  height: number,
  maxDimension: number
): { width: number; height: number; scaled: boolean } {
  const safeW = Math.max(1, Math.round(width));
  const safeH = Math.max(1, Math.round(height));
  const cap = Math.max(1, Math.round(maxDimension));
  const longest = Math.max(safeW, safeH);

  if (longest <= cap) {
    return { width: safeW, height: safeH, scaled: false };
  }

  const ratio = cap / longest;
  return {
    width: Math.max(1, Math.round(safeW * ratio)),
    height: Math.max(1, Math.round(safeH * ratio)),
    scaled: true,
  };
}

/**
 * Validate cumulative byte size of one or more files before constructing a
 * multipart request. Returns an actionable message if total bytes exceed `maxBytes`.
 */
export function validateUploadPayloadSize(
  files: Array<Pick<File, "name" | "size"> | null | undefined>,
  maxBytes: number = MAX_DIRECT_UPLOAD_BYTES
): PayloadSizeValidationResult {
  const present = files.filter(
    (f): f is Pick<File, "name" | "size"> => f !== null && f !== undefined
  );
  const totalBytes = present.reduce(
    (sum, item) => sum + Math.max(0, Number(item.size) || 0),
    0
  );

  if (totalBytes <= maxBytes) {
    return {
      valid: true,
      totalBytes,
      maxBytes,
      fileCount: present.length,
      error: null,
    };
  }

  const limitLabel = formatFileSize(maxBytes);
  const totalLabel = formatFileSize(totalBytes);
  const singleFile = present.length === 1 ? present[0] : null;
  const isPdf = singleFile ? /\.pdf$/i.test(singleFile.name) : false;

  const error = singleFile
    ? isPdf
      ? `PDF "${singleFile.name}" is ${totalLabel}, which exceeds the ${limitLabel} upload limit. Compress the PDF or scan at 150 DPI and try again.`
      : `File "${singleFile.name}" is ${totalLabel}, which exceeds the ${limitLabel} upload limit. Choose a smaller file and try again.`
    : `Selected ${present.length} files total ${totalLabel}, which exceeds the ${limitLabel} combined upload limit. Upload fewer files at once or use smaller attachments.`;

  return {
    valid: false,
    totalBytes,
    maxBytes,
    fileCount: present.length,
    error,
  };
}

/**
 * Throw `UploadLimitError` when the cumulative upload payload exceeds `maxBytes`.
 */
export function assertUploadPayloadSize(
  files: Array<Pick<File, "name" | "size"> | null | undefined>,
  maxBytes: number = MAX_DIRECT_UPLOAD_BYTES
): void {
  const check = validateUploadPayloadSize(files, maxBytes);
  if (!check.valid && check.error) {
    throw new UploadLimitError(check.error, check.totalBytes, check.maxBytes);
  }
}

function toJpegFilename(originalName: string): string {
  const trimmed = originalName.trim() || "upload.jpg";
  if (/\.jpe?g$/i.test(trimmed)) return trimmed;
  if (COMPRESSIBLE_IMAGE_EXTENSIONS.test(trimmed)) {
    return trimmed.replace(COMPRESSIBLE_IMAGE_EXTENSIONS, ".jpg");
  }
  return `${trimmed}.jpg`;
}

async function encodeImageWithBrowserCanvas(
  file: File,
  maxDimension: number,
  quality: number
): Promise<{ blob: Blob; scaled: boolean } | null> {
  if (typeof document === "undefined") {
    return null;
  }

  const drawSource = async (): Promise<{
    source: CanvasImageSource;
    width: number;
    height: number;
    cleanup: () => void;
  }> => {
    if (typeof createImageBitmap === "function") {
      const bitmap = await createImageBitmap(file);
      return {
        source: bitmap,
        width: bitmap.width,
        height: bitmap.height,
        cleanup: () => bitmap.close(),
      };
    }

    const objectUrl = URL.createObjectURL(file);
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const element = new Image();
      element.onload = () => resolve(element);
      element.onerror = () => reject(new Error("Could not decode image."));
      element.src = objectUrl;
    });
    return {
      source: img,
      width: img.naturalWidth || img.width,
      height: img.naturalHeight || img.height,
      cleanup: () => URL.revokeObjectURL(objectUrl),
    };
  };

  const loaded = await drawSource();
  try {
    const target = computeScaledDimensions(
      loaded.width,
      loaded.height,
      maxDimension
    );
    const canvas = document.createElement("canvas");
    canvas.width = target.width;
    canvas.height = target.height;

    const ctx = canvas.getContext("2d");
    if (!ctx) return null;

    // Fill white behind transparent PNG/WebP images before JPEG encoding
    ctx.fillStyle = "#FFFFFF";
    ctx.fillRect(0, 0, target.width, target.height);
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(loaded.source, 0, 0, target.width, target.height);

    const exportJpeg = (q: number) =>
      new Promise<Blob | null>((resolve) => {
        canvas.toBlob((blob) => resolve(blob), "image/jpeg", q);
      });

    let blob = await exportJpeg(quality);
    if (blob && blob.size > SECONDARY_COMPRESSION_TRIGGER_BYTES) {
      const tighter = await exportJpeg(Math.min(quality, 0.72));
      if (tighter && tighter.size < blob.size) {
        blob = tighter;
      }
    }

    if (!blob) return null;
    return { blob, scaled: target.scaled };
  } finally {
    loaded.cleanup();
  }
}

/**
 * Compress a phone photo (JPEG, PNG, WebP) using HTML Canvas while preserving
 * crisp text and edges well above OpenCV's 500x300 / blur >= 80 thresholds.
 * PDFs and non-compressible files are returned untouched immediately.
 */
export async function compressImageForUpload(
  file: File,
  options: ImageCompressionOptions = {}
): Promise<File> {
  if (!isCompressibleImageFile(file)) {
    return file;
  }

  const maxDimension =
    options.maxDimension ?? DEFAULT_IMAGE_COMPRESSION_OPTIONS.maxDimension;
  const quality = options.quality ?? DEFAULT_IMAGE_COMPRESSION_OPTIONS.quality;

  try {
    let encodedBlob: Blob | null = null;
    let wasScaled = false;

    if (options.encoder) {
      encodedBlob = await options.encoder(file, { maxDimension, quality });
      wasScaled = true;
    } else {
      const result = await encodeImageWithBrowserCanvas(
        file,
        maxDimension,
        quality
      );
      if (result) {
        encodedBlob = result.blob;
        wasScaled = result.scaled;
      }
    }

    if (!encodedBlob || encodedBlob.size === 0) {
      return file;
    }

    // Avoid bloating an already-compact image when no downscaling was needed
    if (!wasScaled && encodedBlob.size >= file.size) {
      return file;
    }

    return new File([encodedBlob], toJpegFilename(file.name), {
      type: "image/jpeg",
      lastModified: file.lastModified || Date.now(),
    });
  } catch {
    // Graceful fallback: return original file so payload guard can still verify size
    return file;
  }
}

/**
 * Compress a single compressible image (passing PDFs through untouched) and
 * verify that the final file fits within `MAX_DIRECT_UPLOAD_BYTES` (4 MB).
 */
export async function prepareSingleFileForUpload(
  file: File,
  options: ImageCompressionOptions & { maxBytes?: number } = {}
): Promise<File> {
  const prepared = await compressImageForUpload(file, options);
  assertUploadPayloadSize([prepared], options.maxBytes ?? MAX_DIRECT_UPLOAD_BYTES);
  return prepared;
}

/**
 * Compress compressible images in a multi-file form and validate that their
 * combined size stays within `MAX_DIRECT_UPLOAD_BYTES` (4 MB) per request.
 */
export async function prepareFilesForUpload(
  files: File[],
  options: ImageCompressionOptions & { maxBytes?: number } = {}
): Promise<File[]> {
  if (files.length === 0) return [];
  const prepared = await Promise.all(
    files.map((file) => compressImageForUpload(file, options))
  );
  assertUploadPayloadSize(prepared, options.maxBytes ?? MAX_DIRECT_UPLOAD_BYTES);
  return prepared;
}
