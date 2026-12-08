"use client";

/**
 * Rentillect — Public Property Detail Dossier (Phase 2 / Module 2)
 *
 * Full Pakistani property sheet featuring an interactive gallery lightbox,
 * auto-routed statutory jurisdiction banner, utility meter & amenity specs,
 * read-only MapLibre GL location map, and sticky rental terms with "Apply for Tenancy".
 */

import { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  Check,
  Flame,
  Loader2,
  MapPin,
  Phone,
  User,
  Zap,
} from "lucide-react";

import { ApplicationModal } from "@/components/applications/ApplicationModal";
import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import { PropertyGalleryLightbox } from "@/components/properties/PropertyGalleryLightbox";
import { PublicHeader } from "@/components/shell/PublicHeader";

const MapPinPicker = dynamic(
  () => import("@/components/map/MapPinPicker").then((m) => m.MapPinPicker),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[280px] w-full items-center justify-center rounded-lg border border-transparent bg-muted/40 text-xs text-muted-foreground">
        Loading neighborhood map...
      </div>
    ),
  }
);
import { fetchMyProfile, fetchPropertyById, formatPKR } from "@/lib/api";
import {
  formatAreaSize,
  formatPropertyLocation,
  getAmenityLabel,
  getMeterLabel,
  getOccupancyLabel,
  getPropertyTypeLabel,
} from "@/lib/propertyMeta";
import { createClient } from "@/lib/supabase/client";
import type { PropertyDetail, UserRole } from "@/types";

export default function PropertyDetailPage() {
  const params = useParams<{ id: string }>();
  const propertyId = params?.id;

  const [property, setProperty] = useState<PropertyDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [applyNotice, setApplyNotice] = useState<string | null>(null);
  const [needsSignInPrompt, setNeedsSignInPrompt] = useState(false);
  const [applyOpen, setApplyOpen] = useState(false);
  const [checkingAuth, setCheckingAuth] = useState(false);
  const [userRoles, setUserRoles] = useState<UserRole[]>([]);

  useEffect(() => {
    if (!propertyId) return;
    let active = true;

    (async () => {
      let token: string | undefined;
      try {
        const {
          data: { session },
        } = await createClient().auth.getSession();
        token = session?.access_token;
      } catch {
        // Ignore unconfigured client in offline tests
      }
      const data = await fetchPropertyById(propertyId, token);
      if (active) setProperty(data);
    })()
      .catch((err) => {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Could not load this property."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [propertyId]);

  async function handleApplyClick() {
    if (!property) return;
    setApplyNotice(null);
    setNeedsSignInPrompt(false);
    setCheckingAuth(true);

    try {
      const supabase = createClient();
      const [
        {
          data: { session },
        },
        {
          data: { user },
        },
      ] = await Promise.all([supabase.auth.getSession(), supabase.auth.getUser()]);

      if (!session?.access_token || !user) {
        setNeedsSignInPrompt(true);
        return;
      }

      if (user.id === property.owner_id) {
        setApplyNotice(
          "This listing belongs to your own landlord account. Owners cannot apply to their own property."
        );
        return;
      }

      const me = await fetchMyProfile(session.access_token);
      setUserRoles(me.roles);
      setApplyOpen(true);
    } catch (err) {
      setApplyNotice(
        err instanceof Error
          ? err.message
          : "Could not verify your account session."
      );
    } finally {
      setCheckingAuth(false);
    }
  }

  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col">
      <PublicHeader />

      <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-7 sm:px-6 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-muted-foreground">
          <Link
            href="/properties"
            className="inline-flex items-center gap-1.5 font-medium text-muted-foreground hover:text-primary"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            All listings
          </Link>
          {property && (
            <span>
              {property.city_name} / {property.area_name}
            </span>
          )}
        </div>

        {loading ? (
          <div className="flex items-center gap-2.5 rounded-xl border border-border bg-card shadow-xs p-10 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin text-primary" />
            <span>Loading property dossier...</span>
          </div>
        ) : error || !property ? (
          <div className="rounded-xl border border-border bg-card shadow-xs p-8 space-y-3">
            <h1 className="font-heading text-lg font-semibold text-foreground">
              Listing unavailable
            </h1>
            <p className="text-sm text-muted-foreground">
              {error || "This property could not be found."}
            </p>
            <Link
              href="/properties"
              className="inline-block rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
            >
              Browse available properties
            </Link>
          </div>
        ) : (
          <>
            <PropertyGalleryLightbox
              title={property.title}
              images={property.images}
            />

            <div className="grid gap-8 lg:grid-cols-12 items-start">
              {/* Left Column: Architectural Property Dossier */}
              <div className="lg:col-span-8 space-y-6">
                <section className="space-y-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded border border-border bg-card px-2.5 py-0.5 text-xs font-medium text-foreground">
                      {getPropertyTypeLabel(property.property_type)}
                    </span>
                    <JurisdictionSeal jurisdiction={property.jurisdiction} />
                  </div>

                  <h1 className="font-heading text-2xl sm:text-3xl font-semibold text-foreground leading-tight">
                    {property.title}
                  </h1>

                  <p className="flex items-center gap-1.5 text-sm text-muted-foreground">
                    <MapPin className="h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
                    <span>
                      {formatPropertyLocation(
                        property.street_address,
                        property.area_name,
                        property.city_name
                      )}
                    </span>
                  </p>
                </section>

                <JurisdictionSeal
                  jurisdiction={property.jurisdiction}
                  variant="panel"
                />

                {/* Core Pakistani Spec Grid */}
                <section className="grid gap-px rounded-lg border border-border bg-border overflow-hidden sm:grid-cols-4">
                  <div className="bg-card p-4 space-y-1">
                    <p className="text-xs text-muted-foreground">Area size</p>
                    <p className="font-heading text-base font-semibold text-foreground">
                      {formatAreaSize(property.area_size, property.area_unit)}
                    </p>
                  </div>
                  <div className="bg-card p-4 space-y-1">
                    <p className="text-xs text-muted-foreground">Layout</p>
                    <p className="font-heading text-base font-semibold tabular-nums text-foreground">
                      {property.bedrooms} bed, {property.bathrooms} bath
                    </p>
                  </div>
                  <div className="bg-card p-4 space-y-1">
                    <p className="text-xs text-muted-foreground">Occupancy</p>
                    <p className="font-heading text-base font-semibold text-foreground">
                      {getOccupancyLabel(property.occupancy_preference)}
                    </p>
                  </div>
                  <div className="bg-card p-4 space-y-1">
                    <p className="text-xs text-muted-foreground">Furnishing</p>
                    <p className="font-heading text-base font-semibold text-foreground">
                      {property.is_furnished ? "Furnished" : "Unfurnished"}
                    </p>
                  </div>
                </section>

                {/* Utility Meters */}
                <section className="rounded-xl border border-border bg-card shadow-xs p-5 space-y-3">
                  <h2 className="font-heading text-base font-semibold text-foreground">
                    Utility meters
                  </h2>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="flex items-center gap-3 rounded-md border border-[var(--divider)] bg-background px-4 py-3">
                      <Zap className="h-4 w-4 text-primary shrink-0" aria-hidden="true" />
                      <div>
                        <p className="text-xs text-muted-foreground">Electricity meter</p>
                        <p className="text-sm font-medium text-foreground">
                          {getMeterLabel(property.electricity_meter)}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-3 rounded-md border border-[var(--divider)] bg-background px-4 py-3">
                      <Flame className="h-4 w-4 text-[var(--brass)] shrink-0" aria-hidden="true" />
                      <div>
                        <p className="text-xs text-muted-foreground">Gas connection</p>
                        <p className="text-sm font-medium text-foreground">
                          {getMeterLabel(property.gas_meter)}
                        </p>
                      </div>
                    </div>
                  </div>
                </section>

                {/* Amenities */}
                {property.amenities.length > 0 && (
                  <section className="rounded-xl border border-border bg-card shadow-xs p-5 space-y-3">
                    <h2 className="font-heading text-base font-semibold text-foreground">
                      Amenities
                    </h2>
                    <ul className="grid gap-2 sm:grid-cols-2">
                      {property.amenities.map((slug) => (
                        <li
                          key={slug}
                          className="flex items-center gap-2 text-sm text-muted-foreground"
                        >
                          <Check className="h-4 w-4 text-primary shrink-0" aria-hidden="true" />
                          <span>{getAmenityLabel(slug)}</span>
                        </li>
                      ))}
                    </ul>
                  </section>
                )}

                {/* Description */}
                {property.description && (
                  <section className="rounded-xl border border-border bg-card shadow-xs p-5 space-y-2.5">
                    <h2 className="font-heading text-base font-semibold text-foreground">
                      Property notes
                    </h2>
                    <p className="max-w-[68ch] whitespace-pre-line text-sm leading-relaxed text-muted-foreground">
                      {property.description}
                    </p>
                  </section>
                )}

                {/* Embedded MapLibre GL Location */}
                {property.latitude != null && property.longitude != null && (
                  <section className="rounded-xl border border-border bg-card shadow-xs p-5 space-y-3">
                    <h2 className="font-heading text-base font-semibold text-foreground">
                      Location on map
                    </h2>
                    <MapPinPicker
                      latitude={property.latitude}
                      longitude={property.longitude}
                      focusLat={property.latitude}
                      focusLng={property.longitude}
                      focusZoom={14.5}
                      readOnly
                      heightClassName="h-72"
                    />
                  </section>
                )}
              </div>

              {/* Right Column: Sticky Financial Term Sheet */}
              <aside className="lg:col-span-4 lg:sticky lg:top-20 space-y-4">
                <div className="rounded-xl border border-border bg-card shadow-xs p-6 space-y-5">
                  <div className="space-y-1 border-b border-[var(--divider)] pb-4">
                    <p className="text-xs text-muted-foreground">Monthly rent</p>
                    <p className="font-heading text-3xl font-semibold tabular-nums text-primary">
                      {formatPKR(property.rent_amount)}
                      <span className="text-sm font-normal text-muted-foreground"> / month</span>
                    </p>
                    {property.available_from && (
                      <p className="text-xs text-muted-foreground">
                        Available from {property.available_from}
                      </p>
                    )}
                  </div>

                  <dl className="space-y-2.5 text-sm">
                    <div className="flex items-center justify-between">
                      <dt className="text-muted-foreground">
                        Security deposit ({property.security_deposit_months} mo)
                      </dt>
                      <dd className="font-medium tabular-nums text-foreground">
                        {formatPKR(
                          property.rent_amount * property.security_deposit_months
                        )}
                      </dd>
                    </div>
                    <div className="flex items-center justify-between">
                      <dt className="text-muted-foreground">
                        Advance rent ({property.advance_rent_months} mo)
                      </dt>
                      <dd className="font-medium tabular-nums text-foreground">
                        {formatPKR(
                          property.rent_amount * property.advance_rent_months
                        )}
                      </dd>
                    </div>
                    <div className="flex items-center justify-between">
                      <dt className="text-muted-foreground">Society maintenance fee</dt>
                      <dd className="font-medium tabular-nums text-foreground">
                        {property.society_maintenance_fee > 0
                          ? `${formatPKR(property.society_maintenance_fee)} / month`
                          : "Included / None"}
                      </dd>
                    </div>
                  </dl>

                  <button
                    type="button"
                    disabled={checkingAuth}
                    onClick={handleApplyClick}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-primary px-4 py-3 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow disabled:opacity-60"
                  >
                    {checkingAuth && (
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    )}
                    Apply to rent
                  </button>

                  {needsSignInPrompt && (
                    <div
                      role="status"
                      className="rounded-md border border-transparent bg-[var(--primary-soft)] p-3.5 space-y-2.5 text-xs text-foreground"
                    >
                      <p className="font-semibold text-primary">
                        Sign in to submit your rental application
                      </p>
                      <p className="leading-relaxed text-muted-foreground">
                        Create a free account or sign in so you can apply, verify
                        your CNIC, and track your agreement.
                      </p>
                      <div className="flex flex-wrap items-center gap-2 pt-0.5">
                        <Link
                          href={`/login?next=${encodeURIComponent(`/properties/${property.id}`)}`}
                          className="rounded-md bg-primary px-3 py-1.5 font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
                        >
                          Sign in
                        </Link>
                        <Link
                          href={`/signup?next=${encodeURIComponent(`/properties/${property.id}`)}`}
                          className="rounded-md border border-primary/30 bg-card px-3 py-1.5 font-medium text-primary hover:bg-background"
                        >
                          Create account
                        </Link>
                      </div>
                    </div>
                  )}

                  {applyNotice && (
                    <p className="rounded-md border border-transparent bg-[var(--primary-soft)] px-3.5 py-2.5 text-xs leading-relaxed text-primary">
                      {applyNotice}
                    </p>
                  )}

                  {property.owner && (
                    <div className="border-t border-[var(--divider)] pt-4 space-y-2">
                      <p className="text-xs font-medium text-muted-foreground">
                        Listed by landlord
                      </p>
                      <div className="flex items-center gap-2 text-sm font-medium text-foreground">
                        <User className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                        <span>{property.owner.full_name}</span>
                      </div>
                      {property.owner.phone && (
                        <div className="flex items-center gap-2 text-xs tabular-nums text-muted-foreground">
                          <Phone className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>{property.owner.phone}</span>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </aside>
            </div>
          </>
        )}
      </main>

      {property && (
        <ApplicationModal
          property={property}
          open={applyOpen}
          userRoles={userRoles}
          onClose={() => setApplyOpen(false)}
          onRoleGranted={(roles) => setUserRoles(roles)}
        />
      )}
    </div>
  );
}
