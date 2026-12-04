"use client";

/**
 * Rentillect — Property Gallery & Keyboard Lightbox (Phase 2 / Module 2)
 *
 * Renders an asymmetric architectural photo mosaic on `/properties/[id]` with
 * click-to-zoom lightbox supporting Escape, Left, and Right keyboard navigation.
 */

import { useEffect, useState } from "react";
import { Building2, ChevronLeft, ChevronRight, X } from "lucide-react";
import { optimizeCloudinaryUrl } from "@/lib/cloudinary";
import type { PropertyImage } from "@/types";

interface PropertyGalleryLightboxProps {
  title: string;
  images: PropertyImage[];
}

export function PropertyGalleryLightbox({
  title,
  images,
}: PropertyGalleryLightboxProps) {
  const [activeIndex, setActiveIndex] = useState<number | null>(null);

  useEffect(() => {
    if (activeIndex === null) return;

    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        setActiveIndex(null);
      } else if (e.key === "ArrowRight") {
        setActiveIndex((prev) =>
          prev === null ? null : (prev + 1) % images.length
        );
      } else if (e.key === "ArrowLeft") {
        setActiveIndex((prev) =>
          prev === null ? null : (prev - 1 + images.length) % images.length
        );
      }
    }

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [activeIndex, images.length]);

  if (images.length === 0) {
    return (
      <div className="flex aspect-[21/9] w-full flex-col items-center justify-center gap-2 rounded-lg border border-border bg-muted text-muted-foreground">
        <Building2 className="h-8 w-8" aria-hidden="true" />
        <p className="text-sm">No listing photographs uploaded yet</p>
      </div>
    );
  }

  const cover = images[0];
  const secondary = images.slice(1, 5);
  const extraCount = Math.max(0, images.length - 5);

  return (
    <>
      <div
        className={`grid gap-2 overflow-hidden rounded-lg border border-border bg-border ${
          secondary.length > 0 ? "lg:grid-cols-12" : ""
        }`}
      >
        <button
          type="button"
          onClick={() => setActiveIndex(0)}
          className={`relative aspect-[16/10] w-full overflow-hidden bg-muted text-left focus:outline-none focus:ring-2 focus:ring-inset focus:ring-primary ${
            secondary.length > 0 ? "lg:col-span-7 lg:aspect-auto lg:min-h-[380px]" : "lg:aspect-[21/9]"
          }`}
          aria-label={`Open cover photograph of ${title}`}
        >
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={optimizeCloudinaryUrl(cover.cloudinary_url, {
              width: 1200,
              crop: "limit",
            })}
            alt={title}
            decoding="async"
            className="h-full w-full object-cover"
          />
          <span className="absolute bottom-3 left-3 rounded bg-[var(--navy)]/80 px-2.5 py-1 text-xs font-medium text-white tabular-nums">
            1 of {images.length} photos
          </span>
        </button>

        {secondary.length > 0 && (
          <div className="grid grid-cols-2 gap-2 lg:col-span-5">
            {secondary.map((img, idx) => {
              const realIdx = idx + 1;
              const showMore = idx === secondary.length - 1 && extraCount > 0;
              return (
                <button
                  key={img.id}
                  type="button"
                  onClick={() => setActiveIndex(realIdx)}
                  className="relative aspect-[16/11] w-full overflow-hidden bg-muted focus:outline-none focus:ring-2 focus:ring-inset focus:ring-primary"
                  aria-label={`Open photo ${realIdx + 1} of ${images.length}`}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={optimizeCloudinaryUrl(img.cloudinary_url, {
                      width: 640,
                      height: 440,
                      crop: "fill",
                    })}
                    alt={`${title} view ${realIdx + 1}`}
                    loading="lazy"
                    decoding="async"
                    className="h-full w-full object-cover"
                  />
                  {showMore && (
                    <span className="absolute inset-0 flex items-center justify-center bg-[var(--navy)]/65 font-heading text-base font-semibold text-white">
                      +{extraCount} more
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        )}
      </div>

      {activeIndex !== null && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Property photograph viewer"
          className="fixed inset-0 z-50 flex flex-col bg-[var(--navy)]/95 text-white"
        >
          <div className="flex items-center justify-between border-b border-white/10 px-5 py-3.5">
            <span className="text-sm font-medium tabular-nums">
              Photo {activeIndex + 1} of {images.length}
            </span>
            <button
              type="button"
              onClick={() => setActiveIndex(null)}
              aria-label="Close photograph viewer"
              className="rounded-md p-1.5 text-white/80 hover:bg-white/10 hover:text-white"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          <div className="relative flex flex-1 items-center justify-center p-4 sm:p-8">
            {images.length > 1 && (
              <button
                type="button"
                onClick={() =>
                  setActiveIndex((activeIndex - 1 + images.length) % images.length)
                }
                aria-label="Previous photo"
                className="absolute left-4 z-10 rounded-full bg-white/10 p-2.5 text-white hover:bg-white/20"
              >
                <ChevronLeft className="h-6 w-6" />
              </button>
            )}

            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={optimizeCloudinaryUrl(images[activeIndex].cloudinary_url, {
                width: 1600,
                crop: "limit",
              })}
              alt={`${title} photo ${activeIndex + 1}`}
              decoding="async"
              className="max-h-[80vh] max-w-full rounded-md object-contain"
            />

            {images.length > 1 && (
              <button
                type="button"
                onClick={() => setActiveIndex((activeIndex + 1) % images.length)}
                aria-label="Next photo"
                className="absolute right-4 z-10 rounded-full bg-white/10 p-2.5 text-white hover:bg-white/20"
              >
                <ChevronRight className="h-6 w-6" />
              </button>
            )}
          </div>
        </div>
      )}
    </>
  );
}
