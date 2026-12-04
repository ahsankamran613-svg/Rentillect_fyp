import { describe, expect, it } from "vitest";
import { optimizeCloudinaryUrl } from "@/lib/cloudinary";

describe("optimizeCloudinaryUrl", () => {
  it("injects f_auto, q_auto, crop, and width into standard Cloudinary URLs", () => {
    const raw =
      "https://res.cloudinary.com/demo/image/upload/v1700000000/rentillect/properties/owner/prop/photo.jpg";
    expect(optimizeCloudinaryUrl(raw, { width: 640, height: 400, crop: "fill" })).toBe(
      "https://res.cloudinary.com/demo/image/upload/f_auto,q_auto,c_fill,w_640,h_400/v1700000000/rentillect/properties/owner/prop/photo.jpg"
    );
  });

  it("supports limit crop without height", () => {
    const raw =
      "https://res.cloudinary.com/demo/image/upload/v1/rentillect/sample.png";
    expect(optimizeCloudinaryUrl(raw, { width: 1200, crop: "limit" })).toBe(
      "https://res.cloudinary.com/demo/image/upload/f_auto,q_auto,c_limit,w_1200/v1/rentillect/sample.png"
    );
  });

  it("preserves URLs that already have Cloudinary transformations", () => {
    const already =
      "https://res.cloudinary.com/demo/image/upload/f_auto,q_auto,w_500/v1/rentillect/sample.png";
    expect(optimizeCloudinaryUrl(already, { width: 640 })).toBe(already);
  });

  it("returns non-Cloudinary or empty URLs unchanged", () => {
    expect(optimizeCloudinaryUrl("https://example.com/photo.jpg", { width: 640 })).toBe(
      "https://example.com/photo.jpg"
    );
    expect(optimizeCloudinaryUrl(null, { width: 640 })).toBe("");
    expect(optimizeCloudinaryUrl(undefined, { width: 640 })).toBe("");
  });
});
