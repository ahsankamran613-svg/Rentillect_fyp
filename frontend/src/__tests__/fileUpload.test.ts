/**
 * Rentillect — Parameterized Client Upload Guard & Compression Tests (Phase 8A)
 *
 * Verifies Vercel Hobby 4.5 MB request-body protections (`MAX_DIRECT_UPLOAD_BYTES = 4 MB`):
 *   - Single-file and multi-file cumulative byte boundary validation
 *   - MIME-type bypass rules (PDFs passed through untouched; JPEG/PNG/WebP compressed)
 *   - Aspect-preserving Canvas downscaling math (never upscales small CNIC captures)
 *   - End-to-end `prepareSingleFileForUpload` and `prepareFilesForUpload` guards
 */

import { describe, expect, it, vi } from "vitest";

import {
  assertUploadPayloadSize,
  compressImageForUpload,
  computeScaledDimensions,
  formatFileSize,
  isCompressibleImageFile,
  MAX_DIRECT_UPLOAD_BYTES,
  prepareFilesForUpload,
  prepareSingleFileForUpload,
  UploadLimitError,
  validateUploadPayloadSize,
} from "@/lib/fileUpload";

const ONE_MB = 1024 * 1024;

function makeMockFile(name: string, sizeBytes: number, type: string): File {
  const safeSize = Math.max(0, sizeBytes);
  const content = new Uint8Array(safeSize);
  return new File([content], name, { type, lastModified: 1_700_000_000_000 });
}

describe("isCompressibleImageFile — MIME-type and extension bypass rules", () => {
  it.each<[string, string, boolean]>([
    ["cnic_front.jpg", "image/jpeg", true],
    ["cnic_back.jpeg", "image/jpg", true],
    ["meter_reading.png", "image/png", true],
    ["repair_photo.webp", "image/webp", true],
    ["CAMERA_IMG.JPG", "IMAGE/JPEG", true],
    ["no_mime_photo.png", "", true],
    ["signed_lease.pdf", "application/pdf", false],
    ["stamped_contract.PDF", "", false],
    ["animation.gif", "image/gif", false],
    ["vector.svg", "image/svg+xml", false],
    ["notes.txt", "text/plain", false],
  ])("file=%s type=%j -> compressible=%s", (name, type, expected) => {
    expect(isCompressibleImageFile({ name, type })).toBe(expected);
  });
});

describe("computeScaledDimensions — aspect-preserving downscaling", () => {
  it.each<[number, number, number, number, number, boolean]>([
    [4000, 3000, 1600, 1600, 1200, true],
    [3000, 4000, 1600, 1200, 1600, true],
    [2400, 2400, 1600, 1600, 1600, true],
    [1600, 900, 1600, 1600, 900, false],
    [800, 500, 1600, 800, 500, false],
  ])(
    "%dx%d capped at %d -> %dx%d (scaled=%s)",
    (w, h, cap, expectedW, expectedH, expectedScaled) => {
      expect(computeScaledDimensions(w, h, cap)).toEqual({
        width: expectedW,
        height: expectedH,
        scaled: expectedScaled,
      });
    }
  );
});

describe("validateUploadPayloadSize — single-file boundaries (4 MB guard)", () => {
  it.each<[string, number, boolean, string | null]>([
    ["empty.pdf", 0, true, null],
    ["draft.pdf", 512 * 1024, true, null],
    ["under_limit.pdf", MAX_DIRECT_UPLOAD_BYTES - 1, true, null],
    ["exact_limit.pdf", MAX_DIRECT_UPLOAD_BYTES, true, null],
    ["over_by_one_byte.pdf", MAX_DIRECT_UPLOAD_BYTES + 1, false, "Compress the PDF"],
    ["large_scan.pdf", 6 * ONE_MB, false, "exceeds the 4.0 MB upload limit"],
    ["huge_photo.jpg", 5 * ONE_MB, false, "exceeds the 4.0 MB upload limit"],
  ])(
    "file=%s size=%d -> valid=%s",
    (name, size, expectedValid, expectedSnippet) => {
      const result = validateUploadPayloadSize([{ name, size }]);
      expect(result.valid).toBe(expectedValid);
      expect(result.totalBytes).toBe(size);
      expect(result.maxBytes).toBe(MAX_DIRECT_UPLOAD_BYTES);
      if (expectedSnippet) {
        expect(result.error).toContain(expectedSnippet);
      } else {
        expect(result.error).toBeNull();
      }
    }
  );
});

describe("validateUploadPayloadSize — multi-file cumulative boundaries", () => {
  it.each<[Array<{ name: string; size: number } | null>, boolean, number]>([
    [
      [
        { name: "elec.jpg", size: 1.5 * ONE_MB },
        { name: "gas.jpg", size: 1.5 * ONE_MB },
      ],
      true,
      3 * ONE_MB,
    ],
    [
      [
        { name: "p1.jpg", size: ONE_MB },
        { name: "p2.jpg", size: ONE_MB },
        { name: "p3.jpg", size: ONE_MB },
        { name: "p4.jpg", size: ONE_MB },
      ],
      true,
      MAX_DIRECT_UPLOAD_BYTES,
    ],
    [
      [
        { name: "p1.jpg", size: ONE_MB },
        { name: "p2.jpg", size: ONE_MB },
        { name: "p3.jpg", size: ONE_MB },
        { name: "p4.jpg", size: ONE_MB + 1 },
      ],
      false,
      MAX_DIRECT_UPLOAD_BYTES + 1,
    ],
    [
      [null, { name: "elec.jpg", size: 2 * ONE_MB }, null],
      true,
      2 * ONE_MB,
    ],
  ])("files=%# -> valid=%s total=%d", (files, expectedValid, expectedTotal) => {
    const res = validateUploadPayloadSize(files);
    expect(res.valid).toBe(expectedValid);
    expect(res.totalBytes).toBe(expectedTotal);
    if (!expectedValid) {
      expect(res.error).toContain("combined upload limit");
      expect(() => assertUploadPayloadSize(files)).toThrow(UploadLimitError);
    } else {
      expect(() => assertUploadPayloadSize(files)).not.toThrow();
    }
  });
});

describe("compressImageForUpload — PDF bypass vs image compression", () => {
  it.each<[string, string, number, boolean]>([
    ["signed_estamp.pdf", "application/pdf", 2 * ONE_MB, false],
    ["vault_notice.PDF", "", 1 * ONE_MB, false],
    ["cnic_front.jpg", "image/jpeg", 5 * ONE_MB, true],
    ["slip_screenshot.png", "image/png", 4 * ONE_MB, true],
    ["meter_photo.webp", "image/webp", 3 * ONE_MB, true],
  ])(
    "file=%s (%s) invokes encoder=%s",
    async (name, type, rawSize, shouldCompress) => {
      const file = makeMockFile(name, rawSize, type);
      const encoder = vi.fn(async () => new Blob([new Uint8Array(350 * 1024)], { type: "image/jpeg" }));

      const output = await compressImageForUpload(file, {
        maxDimension: 1600,
        quality: 0.85,
        encoder,
      });

      if (shouldCompress) {
        expect(encoder).toHaveBeenCalledTimes(1);
        expect(encoder).toHaveBeenCalledWith(file, {
          maxDimension: 1600,
          quality: 0.85,
        });
        expect(output.type).toBe("image/jpeg");
        expect(output.name.toLowerCase()).toMatch(/\.jpe?g$/);
        expect(output.size).toBe(350 * 1024);
      } else {
        expect(encoder).not.toHaveBeenCalled();
        expect(output).toBe(file);
        expect(output.size).toBe(rawSize);
      }
    }
  );
});

describe("prepareSingleFileForUpload & prepareFilesForUpload — integrated guard", () => {
  it("compresses an 8 MB phone photo down under 4 MB and passes validation", async () => {
    const bigPhoto = makeMockFile("cnic_phone_capture.jpg", 8 * ONE_MB, "image/jpeg");
    const encoder = vi.fn(async () => new Blob([new Uint8Array(420 * 1024)], { type: "image/jpeg" }));

    const prepared = await prepareSingleFileForUpload(bigPhoto, { encoder });
    expect(prepared.size).toBe(420 * 1024);
    expect(prepared.type).toBe("image/jpeg");
  });

  it("rejects an oversized 5 MB PDF without invoking image compression", async () => {
    const bigPdf = makeMockFile("scanned_lease.pdf", 5 * ONE_MB, "application/pdf");
    const encoder = vi.fn(async () => new Blob([new Uint8Array(100)], { type: "image/jpeg" }));

    await expect(
      prepareSingleFileForUpload(bigPdf, { encoder })
    ).rejects.toBeInstanceOf(UploadLimitError);
    expect(encoder).not.toHaveBeenCalled();
  });

  it("rejects a multi-photo batch when compressed total still exceeds 4 MB", async () => {
    const photos = [
      makeMockFile("a.jpg", 6 * ONE_MB, "image/jpeg"),
      makeMockFile("b.jpg", 6 * ONE_MB, "image/jpeg"),
      makeMockFile("c.jpg", 6 * ONE_MB, "image/jpeg"),
      makeMockFile("d.jpg", 6 * ONE_MB, "image/jpeg"),
    ];
    const encoder = vi.fn(async () => new Blob([new Uint8Array(1.2 * ONE_MB)], { type: "image/jpeg" }));

    await expect(
      prepareFilesForUpload(photos, { encoder })
    ).rejects.toBeInstanceOf(UploadLimitError);
    expect(encoder).toHaveBeenCalledTimes(4);
  });
});

describe("formatFileSize — human-readable formatting", () => {
  it.each<[number, string]>([
    [0, "0 B"],
    [512, "512 B"],
    [420 * 1024, "420 KB"],
    [4 * ONE_MB, "4.0 MB"],
    [12 * ONE_MB, "12 MB"],
  ])("%d bytes -> %s", (bytes, expected) => {
    expect(formatFileSize(bytes)).toBe(expected);
  });
});
