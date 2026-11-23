"use client";

/**
 * Rentillect — Cloudinary Property Photo Manager (Phase 2 / Module 2)
 *
 * Uploads public listing photos directly from the browser to Cloudinary using
 * the unsigned preset `rentillect-listings` (auto-WebP), saves metadata to
 * `POST /api/v1/properties/{id}/images`, and deletes from both DB & Cloudinary
 * via `DELETE /api/v1/properties/{id}/images/{img_id}`.
 */

import { useRef, useState } from "react";
import { ImagePlus, Loader2, Star, Trash2, Upload } from "lucide-react";

import { deletePropertyImage, savePropertyImage } from "@/lib/api";
import type { PropertyImage } from "@/types";

const CLOUD_NAME = process.env.NEXT_PUBLIC_CLOUDINARY_CLOUD_NAME || "";
const UPLOAD_PRESET =
  process.env.NEXT_PUBLIC_CLOUDINARY_UPLOAD_PRESET || "rentillect-listings";

interface CloudinaryPhotoManagerProps {
  propertyId: string;
  token: string;
  images: PropertyImage[];
  onImagesChange: (next: PropertyImage[]) => void;
}

export function CloudinaryPhotoManager({
  propertyId,
  token,
  images,
  onImagesChange,
}: CloudinaryPhotoManagerProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [uploading, setUploading] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const hasCloudinary =
    Boolean(CLOUD_NAME) && !CLOUD_NAME.includes("<cloud-name>");

  async function handleFileSelect(files: FileList | null) {
    if (!files || files.length === 0) return;
    if (!hasCloudinary) {
      setError(
        "Cloudinary upload is not configured yet. Add NEXT_PUBLIC_CLOUDINARY_CLOUD_NAME in frontend/.env.local."
      );
      return;
    }

    setError(null);
    setUploading(true);
    let current = [...images];

    try {
      for (const file of Array.from(files)) {
        if (!file.type.startsWith("image/")) {
          throw new Error(`"${file.name}" is not an image file.`);
        }
        if (file.size > 10 * 1024 * 1024) {
          throw new Error(`"${file.name}" exceeds the 10 MB photo limit.`);
        }

        const formData = new FormData();
        formData.append("file", file);
        formData.append("upload_preset", UPLOAD_PRESET);
        formData.append("folder", `rentillect/properties/${propertyId}`);

        const cloudRes = await fetch(
          `https://api.cloudinary.com/v1_1/${encodeURIComponent(CLOUD_NAME)}/image/upload`,
          { method: "POST", body: formData }
        );

        if (!cloudRes.ok) {
          const errJson = (await cloudRes.json().catch(() => null)) as {
            error?: { message?: string };
          } | null;
          throw new Error(
            errJson?.error?.message ||
              "Cloudinary upload failed. Verify your unsigned upload preset."
          );
        }

        const uploaded = (await cloudRes.json()) as {
          secure_url: string;
          public_id: string;
        };

        const saved = await savePropertyImage(token, propertyId, {
          cloudinary_url: uploaded.secure_url,
          cloudinary_public_id: uploaded.public_id,
          display_order: current.length,
        });

        current = [...current, saved];
        onImagesChange(current);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not upload photo.");
    } finally {
      setUploading(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    }
  }

  async function handleDelete(imgId: string) {
    setError(null);
    setDeletingId(imgId);
    try {
      await deletePropertyImage(token, propertyId, imgId);
      const remaining = images.filter((img) => img.id !== imgId);
      // Reflect backend cover-photo promotion if the cover was deleted
      if (remaining.length > 0 && !remaining.some((i) => i.is_cover)) {
        remaining[0] = { ...remaining[0], is_cover: true };
      }
      onImagesChange(remaining);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete photo.");
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="space-y-4">
      <div className="rounded-lg border border-dashed border-[#B7C7BE] bg-[#F7F8F6] p-6 text-center space-y-3">
        <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-md bg-white border border-[#D5DED8] text-[#0F3D2E]">
          {uploading ? (
            <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" />
          ) : (
            <Upload className="h-5 w-5" aria-hidden="true" />
          )}
        </div>
        <div className="space-y-1">
          <p className="text-sm font-medium text-[#13201B]">
            Upload listing photos to Cloudinary
          </p>
          <p className="text-xs text-[#4C5E56]">
            JPG, PNG, or WebP up to 10 MB each. The first photo becomes the cover image automatically.
          </p>
        </div>

        <input
          ref={fileInputRef}
          type="file"
          accept="image/*"
          multiple
          onChange={(e) => handleFileSelect(e.target.files)}
          className="sr-only"
          id="property-photo-upload"
          disabled={uploading}
        />
        <label
          htmlFor="property-photo-upload"
          className={`inline-flex cursor-pointer items-center gap-2 rounded-md bg-[#0F3D2E] px-4 py-2 text-sm font-medium text-white hover:bg-[#1F5C48] ${
            uploading ? "pointer-events-none opacity-60" : ""
          }`}
        >
          <ImagePlus className="h-4 w-4" aria-hidden="true" />
          {uploading ? "Uploading photos..." : "Choose photos"}
        </label>

        {!hasCloudinary && (
          <p className="text-xs text-[#92400e]">
            Cloudinary cloud name is missing in <code>frontend/.env.local</code>. Configure{" "}
            <code>NEXT_PUBLIC_CLOUDINARY_CLOUD_NAME</code> and preset{" "}
            <code>{UPLOAD_PRESET}</code> to enable live uploads.
          </p>
        )}
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-md border border-[#dc2626]/30 bg-[#fef2f2] px-4 py-3 text-sm text-[#991b1b]"
        >
          {error}
        </div>
      )}

      {images.length > 0 ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {images.map((img) => (
            <div
              key={img.id}
              className="group relative overflow-hidden rounded-lg border border-[#D5DED8] bg-white"
            >
              <div className="aspect-[16/10] w-full bg-[#eef2ef]">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={img.cloudinary_url}
                  alt="Property photo"
                  className="h-full w-full object-cover"
                />
              </div>

              <div className="flex items-center justify-between px-3 py-2 text-xs">
                {img.is_cover ? (
                  <span className="inline-flex items-center gap-1 font-medium text-[#0F3D2E]">
                    <Star className="h-3.5 w-3.5 fill-current" aria-hidden="true" />
                    Cover photo
                  </span>
                ) : (
                  <span className="text-[#4C5E56]">Gallery photo</span>
                )}

                <button
                  type="button"
                  onClick={() => handleDelete(img.id)}
                  disabled={deletingId === img.id}
                  className="inline-flex items-center gap-1 rounded px-2 py-1 text-[#991b1b] hover:bg-[#fef2f2] disabled:opacity-50"
                >
                  {deletingId === img.id ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  ) : (
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  Remove
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <p className="text-xs text-[#4C5E56]">
          No photos uploaded yet. You can upload photos now or return later from Edit property.
        </p>
      )}
    </div>
  );
}
