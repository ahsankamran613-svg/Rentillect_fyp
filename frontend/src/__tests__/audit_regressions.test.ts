import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

import {
  canAccessPath,
  isSafeInternalRedirectPath,
  propertyWizardSchema,
} from "@/lib/validators";

const SRC_ROOT = resolve(__dirname, "..");

describe("Audit 1.7 — Open redirect prevention on ?next=", () => {
  it.each([
    ["//example.com", false],
    ["//evil.pk/login", false],
    ["https://evil.com/landlord", false],
    ["http://localhost:3000/landlord", false],
    ["/\\evil.com", false],
    ["javascript:alert(1)", false],
    ["", false],
    [null, false],
    [undefined, false],
    ["/landlord", true],
    ["/landlord/leases/123", true],
    ["/tenant/applications?tab=active", true],
    ["/properties", true],
  ])("isSafeInternalRedirectPath(%s) -> %s", (input, expected) => {
    expect(isSafeInternalRedirectPath(input)).toBe(expected);
  });

  it("canAccessPath rejects protocol-relative external URLs for any role", () => {
    expect(canAccessPath("//example.com", ["landlord", "tenant", "admin"])).toBe(
      false
    );
    expect(canAccessPath("https://evil.com", ["admin"])).toBe(false);
    expect(canAccessPath("/landlord/properties", ["landlord"])).toBe(true);
    expect(canAccessPath("/landlord/properties", ["tenant"])).toBe(false);
  });
});

describe("Audit 2.7 — electricity_meter schema alignment with FastAPI", () => {
  const baseProperty = {
    title: "10 Marla Upper Portion E-11",
    description: "Well-maintained portion",
    property_type: "upper_portion" as const,
    area_size: 10,
    area_unit: "marla" as const,
    bedrooms: 3,
    bathrooms: 3,
    is_furnished: false,
    occupancy_preference: "family_only" as const,
    gas_meter: "lpg_cylinder" as const,
    city_id: 1,
    area_id: 10,
    street_address: "Street 12",
    latitude: 33.7,
    longitude: 72.97,
    rent_amount: 95000,
    security_deposit_months: 2,
    advance_rent_months: 1,
    society_maintenance_fee: 3000,
    amenities: ["parking"],
    available_from: "2026-12-01",
    status: "active" as const,
  };

  it.each(["separate", "shared", "none"] as const)(
    "accepts valid electricity_meter='%s'",
    (meter) => {
      const parsed = propertyWizardSchema.safeParse({
        ...baseProperty,
        electricity_meter: meter,
      });
      expect(parsed.success).toBe(true);
    }
  );

  it("rejects electricity_meter='lpg_cylinder' before hitting FastAPI 422", () => {
    const parsed = propertyWizardSchema.safeParse({
      ...baseProperty,
      electricity_meter: "lpg_cylinder",
    });
    expect(parsed.success).toBe(false);
  });
});

describe("Audit 3.3, 4.1, 4.2, 4.3, 4.4 — UI & Realtime regression invariants", () => {
  it("4.1 TenancyChatHub uses roomsRef (not rooms) in Realtime effect deps and labels Admin Mediation", () => {
    const src = readFileSync(
      resolve(SRC_ROOT, "components/chat/TenancyChatHub.tsx"),
      "utf-8"
    );
    expect(src).toContain("roomsRef.current = rooms");
    expect(src).toContain(
      "}, [activeRoomId, currentUserId, loadMessages, profile?.full_name]);"
    );
    expect(src).toContain('"Admin Mediation"');
    expect(src).toContain('"Rentillect System"');
  });

  it("4.2 PublicHeader gates List a property by landlord role and avoids mobile wrapping", () => {
    const src = readFileSync(
      resolve(SRC_ROOT, "components/shell/PublicHeader.tsx"),
      "utf-8"
    );
    expect(src).toContain('effectiveRoles.includes("landlord")');
    expect(src).toContain("{isLandlord && (");
    expect(src).toContain("whitespace-nowrap");
  });

  it("4.3 PropertiesMapView configures mobile-safe NavigationControl and asymmetric fitBounds padding", () => {
    const src = readFileSync(
      resolve(SRC_ROOT, "components/map/PropertiesMapView.tsx"),
      "utf-8"
    );
    expect(src).toContain('isMobileViewport ? "bottom-right" : "top-right"');
    expect(src).toContain("padding: { top: 68, right: 68, bottom: 76, left: 40 }");
  });

  it("3.2 & 4.4 Admin consoles preserve 0 visit fee, debounce+abort search, prune filtered rows, and confirm deletes", () => {
    const catalog = readFileSync(
      resolve(SRC_ROOT, "components/admin/AdminCatalogConsole.tsx"),
      "utf-8"
    );
    expect(catalog).toContain("confirmDeleteVendorId");
    expect(catalog).toContain("confirmDeleteLawId");
    expect(catalog).not.toContain("Number(vFee) || 1000");

    const moderation = readFileSync(
      resolve(SRC_ROOT, "components/admin/AdminModerationConsole.tsx"),
      "utf-8"
    );
    expect(moderation).toContain("AbortController");
    expect(moderation).toContain("debouncedSearch");
    expect(moderation).toContain("prev.filter((u) => u.id !== updated.id)");

    const disputes = readFileSync(
      resolve(SRC_ROOT, "components/admin/AdminDisputesConsole.tsx"),
      "utf-8"
    );
    expect(disputes).toContain("prev.filter((d) => d.id !== updated.id)");
  });

  it("3.3 MaintenanceTab includes Retry button and SettlementRenewalPanel syncs otherItems", () => {
    const maint = readFileSync(
      resolve(SRC_ROOT, "components/maintenance/MaintenanceTab.tsx"),
      "utf-8"
    );
    expect(maint).toContain("onClick={() => void loadData()}");
    expect(maint).toContain("Retry");

    const settlement = readFileSync(
      resolve(SRC_ROOT, "components/payments/SettlementRenewalPanel.tsx"),
      "utf-8"
    );
    expect(settlement).toContain("setOtherItems(existing?.other_deductions ?? [])");
    expect(settlement).toContain('existing.status === "accepted"');
  });

  it("1.4 CloudinaryPhotoManager uses backend-signed uploads instead of unsigned preset", () => {
    const mgr = readFileSync(
      resolve(SRC_ROOT, "components/properties/CloudinaryPhotoManager.tsx"),
      "utf-8"
    );
    expect(mgr).toContain("signPropertyImageUpload");
    expect(mgr).not.toContain("upload_preset");
  });
});
