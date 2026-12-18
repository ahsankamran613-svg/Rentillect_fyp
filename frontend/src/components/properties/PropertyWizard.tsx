"use client";

/**
 * Rentillect — 4-Step Landlord Property Wizard (Phase 2 / Module 2)
 *
 * Guides landlords through a sequential 4-step listing flow validated by Zod:
 *   1. Type & Pakistani Specs
 *   2. Location & Map Pin (auto-detects Pakistani legal jurisdiction)
 *   3. Rent & Terms
 *   4. Cloudinary Photos
 * Supports both creating new listings and editing existing ones.
 */

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm, type Resolver } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Check, Loader2 } from "lucide-react";

import { CloudinaryPhotoManager } from "@/components/properties/CloudinaryPhotoManager";
import {
  StepLocation,
  StepSpecs,
  StepTerms,
} from "@/components/properties/PropertyWizardSteps";
import {
  createProperty,
  fetchAreasByCity,
  fetchCities,
  updateProperty,
} from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import { getFurnishingStatus } from "@/lib/propertyMeta";
import {
  propertyWizardSchema,
  type PropertyWizardValues,
} from "@/lib/validators";
import type { Area, City, PropertyDetail, PropertyImage } from "@/types";

const WIZARD_STEPS = [
  { id: 1, title: "Property type & details" },
  { id: 2, title: "Location & map pin" },
  { id: 3, title: "Rent & terms" },
  { id: 4, title: "Photos & publish" },
] as const;

const STEP_FIELDS: Record<1 | 2 | 3, (keyof PropertyWizardValues)[]> = {
  1: [
    "title",
    "description",
    "property_type",
    "area_size",
    "area_unit",
    "bedrooms",
    "bathrooms",
    "furnishing_status",
    "govt_hiring_mode",
    "govt_hiring_bps_min",
    "govt_hiring_bps_max",
    "govt_hiring_notes",
    "occupancy_preference",
    "electricity_meter",
    "gas_meter",
  ],
  2: ["city_id", "area_id", "street_address", "latitude", "longitude"],
  3: [
    "rent_amount",
    "security_deposit_months",
    "advance_rent_months",
    "society_maintenance_fee",
    "available_from",
    "status",
  ],
};

interface PropertyWizardProps {
  initialProperty?: PropertyDetail;
}

export function PropertyWizard({ initialProperty }: PropertyWizardProps) {
  const router = useRouter();
  const [step, setStep] = useState<1 | 2 | 3 | 4>(1);
  const [savedPropertyId, setSavedPropertyId] = useState<string | null>(
    initialProperty?.id ?? null
  );
  const [images, setImages] = useState<PropertyImage[]>(
    initialProperty?.images ?? []
  );
  const [accessToken, setAccessToken] = useState<string>("");
  const [cities, setCities] = useState<City[]>([]);
  const [areas, setAreas] = useState<Area[]>([]);
  const [loadingAreas, setLoadingAreas] = useState(false);
  const [saving, setSaving] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [currentStatus, setCurrentStatus] = useState<"draft" | "active">(
    initialProperty?.status === "active" || initialProperty?.status === "occupied"
      ? "active"
      : "draft"
  );
  const [saveNotice, setSaveNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isEditMode = Boolean(savedPropertyId);

  const {
    register,
    watch,
    setValue,
    trigger,
    handleSubmit,
    formState: { errors },
  } = useForm<PropertyWizardValues>({
    resolver: zodResolver(propertyWizardSchema) as Resolver<PropertyWizardValues>,
    defaultValues: initialProperty
      ? {
          title: initialProperty.title,
          description: initialProperty.description ?? "",
          property_type: initialProperty.property_type,
          area_size: initialProperty.area_size,
          area_unit: initialProperty.area_unit,
          bedrooms: initialProperty.bedrooms,
          bathrooms: initialProperty.bathrooms,
          is_furnished: initialProperty.is_furnished,
          furnishing_status: getFurnishingStatus(
            initialProperty.furnishing_status,
            initialProperty.is_furnished
          ),
          govt_hiring_mode: initialProperty.govt_hiring_mode ?? "not_eligible",
          govt_hiring_bps_min: initialProperty.govt_hiring_bps_min ?? null,
          govt_hiring_bps_max: initialProperty.govt_hiring_bps_max ?? null,
          govt_hiring_notes: initialProperty.govt_hiring_notes ?? "",
          occupancy_preference: initialProperty.occupancy_preference,
          electricity_meter: initialProperty.electricity_meter,
          gas_meter: initialProperty.gas_meter,
          city_id: initialProperty.city_id,
          area_id: initialProperty.area_id,
          street_address: initialProperty.street_address ?? "",
          latitude: initialProperty.latitude,
          longitude: initialProperty.longitude,
          rent_amount: initialProperty.rent_amount,
          security_deposit_months: initialProperty.security_deposit_months,
          advance_rent_months: initialProperty.advance_rent_months,
          society_maintenance_fee: initialProperty.society_maintenance_fee,
          amenities: initialProperty.amenities ?? [],
          available_from: initialProperty.available_from ?? "",
          status: initialProperty.status === "draft" ? "draft" : "active",
        }
      : {
          title: "",
          description: "",
          property_type: "upper_portion",
          area_size: 10,
          area_unit: "marla",
          bedrooms: 3,
          bathrooms: 3,
          is_furnished: false,
          furnishing_status: "unfurnished",
          govt_hiring_mode: "not_eligible",
          govt_hiring_bps_min: null,
          govt_hiring_bps_max: null,
          govt_hiring_notes: "",
          occupancy_preference: "family_only",
          electricity_meter: "separate",
          gas_meter: "separate",
          city_id: 0,
          area_id: 0,
          street_address: "",
          latitude: null,
          longitude: null,
          rent_amount: 85000,
          security_deposit_months: 2,
          advance_rent_months: 1,
          society_maintenance_fee: 0,
          amenities: [],
          available_from: "",
          status: "draft",
        },
  });

  useEffect(() => {
    let active = true;
    createClient()
      .auth.getSession()
      .then(({ data }) => {
        if (active && data.session?.access_token) {
          setAccessToken(data.session.access_token);
        }
      });

    fetchCities()
      .then((list) => {
        if (active) setCities(list);
      })
      .catch((err) => {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Could not load Pakistani cities."
          );
        }
      });

    return () => {
      active = false;
    };
  }, []);

  // Load initial city's areas when editing an existing listing
  useEffect(() => {
    if (!initialProperty?.city_id) return;
    let active = true;
    setLoadingAreas(true);
    fetchAreasByCity(initialProperty.city_id)
      .then((list) => {
        if (active) setAreas(list);
      })
      .finally(() => {
        if (active) setLoadingAreas(false);
      });
    return () => {
      active = false;
    };
  }, [initialProperty?.city_id]);

  async function handleCityChange(nextCityId: number) {
    setValue("city_id", nextCityId, { shouldValidate: true });
    setValue("area_id", 0);
    setAreas([]);
    const city = cities.find((c) => c.id === nextCityId);
    if (city) {
      setValue("latitude", city.center_lat);
      setValue("longitude", city.center_lng);
    }
    if (!nextCityId) return;

    setLoadingAreas(true);
    try {
      const list = await fetchAreasByCity(nextCityId);
      setAreas(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load areas.");
    } finally {
      setLoadingAreas(false);
    }
  }

  function handleAreaChange(nextAreaId: number) {
    setValue("area_id", nextAreaId, { shouldValidate: true });
    const area = areas.find((a) => a.id === nextAreaId);
    if (area?.center_lat != null && area?.center_lng != null) {
      setValue("latitude", area.center_lat);
      setValue("longitude", area.center_lng);
    }
  }

  async function goNext() {
    setError(null);
    if (step === 1 || step === 2) {
      const valid = await trigger(STEP_FIELDS[step]);
      if (valid) setStep((step + 1) as 2 | 3);
    }
  }

  async function persistListing(values: PropertyWizardValues) {
    setError(null);
    setSaveNotice(null);
    setSaving(true);
    try {
      const {
        data: { session },
      } = await createClient().auth.getSession();
      const token = session?.access_token || accessToken;
      if (!token) {
        throw new Error("Your session expired. Sign in again to save this listing.");
      }
      setAccessToken(token);

      const payload = {
        ...values,
        is_furnished: values.furnishing_status === "furnished",
        govt_hiring_bps_min:
          values.govt_hiring_mode === "not_eligible"
            ? null
            : values.govt_hiring_bps_min ?? null,
        govt_hiring_bps_max:
          values.govt_hiring_mode === "not_eligible"
            ? null
            : values.govt_hiring_bps_max ?? null,
        govt_hiring_notes:
          values.govt_hiring_mode === "not_eligible"
            ? null
            : values.govt_hiring_notes || null,
        status: savedPropertyId ? values.status : ("draft" as const),
        description: values.description || null,
        street_address: values.street_address || null,
        available_from: values.available_from || null,
      };

      const result = savedPropertyId
        ? await updateProperty(token, savedPropertyId, payload)
        : await createProperty(token, payload);

      setSavedPropertyId(result.id);
      setCurrentStatus(result.status === "draft" ? "draft" : "active");
      setImages(result.images);
      setSaveNotice(
        savedPropertyId
          ? "Changes saved. You can update photos below or return to your properties."
          : "Draft saved privately. Upload property photos below, then publish when ready."
      );
      setStep(4);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to save property listing."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handlePublishListing() {
    if (!savedPropertyId) return;
    setError(null);
    setPublishing(true);
    try {
      const {
        data: { session },
      } = await createClient().auth.getSession();
      const token = session?.access_token || accessToken;
      if (!token) {
        throw new Error("Your session expired. Sign in again to publish.");
      }
      await updateProperty(token, savedPropertyId, { status: "active" });
      setCurrentStatus("active");
      router.push("/landlord/properties");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to publish listing."
      );
    } finally {
      setPublishing(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Sequential 4-step progress strip */}
      <nav aria-label="Property listing steps">
        <ol className="grid gap-2 sm:grid-cols-4">
          {WIZARD_STEPS.map((item) => {
            const isCurrent = step === item.id;
            const isDone = step > item.id || (item.id < 4 && isEditMode);
            const canClick = item.id < 4 ? isEditMode || item.id <= step : isEditMode;

            return (
              <li key={item.id}>
                <button
                  type="button"
                  disabled={!canClick}
                  onClick={() => canClick && setStep(item.id)}
                  className={`flex w-full items-center gap-2.5 rounded-lg border px-3.5 py-2.5 text-left transition-colors ${
                    isCurrent
                      ? "border-primary bg-primary text-white"
                      : isDone
                        ? "border-primary/30 bg-card text-foreground hover:bg-[var(--primary-soft)]"
                        : "border-border bg-card text-muted-foreground cursor-not-allowed"
                  }`}
                >
                  <span
                    className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-xs font-semibold tabular-nums ${
                      isCurrent
                        ? "bg-card text-primary"
                        : isDone
                          ? "bg-[var(--primary-soft)] text-primary"
                          : "bg-muted text-muted-foreground"
                    }`}
                  >
                    {isDone && !isCurrent ? (
                      <Check className="h-3 w-3" aria-hidden="true" />
                    ) : (
                      item.id
                    )}
                  </span>
                  <span className="text-xs font-medium truncate">{item.title}</span>
                </button>
              </li>
            );
          })}
        </ol>
      </nav>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-transparent bg-[var(--destructive-soft)] px-4 py-3 text-sm text-[var(--destructive-ink)]"
        >
          {error}
        </div>
      )}

      {saveNotice && (
        <div className="rounded-lg border border-transparent bg-[var(--primary-soft)] px-4 py-3 text-sm text-primary">
          {saveNotice}
        </div>
      )}

      <form
        onSubmit={handleSubmit(persistListing)}
        className="rounded-xl border border-border bg-card shadow-xs p-6 sm:p-7 space-y-6"
      >
        {step === 1 && (
          <StepSpecs
            register={register}
            errors={errors}
            watch={watch}
            setValue={setValue}
          />
        )}

        {step === 2 && (
          <StepLocation
            register={register}
            errors={errors}
            watch={watch}
            setValue={setValue}
            cities={cities}
            areas={areas}
            loadingAreas={loadingAreas}
            onCityChange={handleCityChange}
            onAreaChange={handleAreaChange}
          />
        )}

        {step === 3 && (
          <StepTerms
            register={register}
            errors={errors}
            watch={watch}
            setValue={setValue}
            isEditMode={isEditMode}
          />
        )}

        {step === 4 && savedPropertyId && (
          <CloudinaryPhotoManager
            propertyId={savedPropertyId}
            token={accessToken}
            images={images}
            onImagesChange={setImages}
          />
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--divider)] pt-5">
          <div>
            {step > 1 ? (
              <button
                type="button"
                onClick={() => setStep((step - 1) as 1 | 2 | 3)}
                className="rounded-md border border-border bg-card px-4 py-2 text-sm font-medium text-foreground hover:bg-muted"
              >
                Back
              </button>
            ) : (
              <Link
                href="/landlord/properties"
                className="rounded-md border border-border bg-card px-4 py-2 text-sm font-medium text-foreground hover:bg-muted"
              >
                Cancel
              </Link>
            )}
          </div>

          <div className="flex items-center gap-3">
            {step < 3 && (
              <button
                type="button"
                onClick={goNext}
                className="rounded-md bg-primary px-5 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
              >
                Continue
              </button>
            )}

            {step === 3 && (
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-2 rounded-md bg-primary px-5 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow disabled:opacity-60"
              >
                {saving && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
                {isEditMode ? "Save changes & manage photos" : "Save draft & add photos"}
              </button>
            )}

            {step === 4 && savedPropertyId && (
              <>
                {currentStatus === "draft" ? (
                  <>
                    <button
                      type="button"
                      disabled={publishing}
                      onClick={() => router.push("/landlord/properties")}
                      className="rounded-md border border-border bg-card px-4 py-2 text-sm font-medium text-foreground hover:bg-muted disabled:opacity-60"
                    >
                      Keep as draft
                    </button>
                    <button
                      type="button"
                      disabled={publishing}
                      onClick={() => void handlePublishListing()}
                      className="inline-flex items-center gap-2 rounded-md bg-primary px-5 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow disabled:opacity-60"
                    >
                      {publishing && (
                        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                      )}
                      {publishing ? "Publishing..." : "Publish listing"}
                    </button>
                  </>
                ) : (
                  <>
                    <Link
                      href={`/properties/${savedPropertyId}`}
                      className="rounded-md border border-border bg-card px-4 py-2 text-sm font-medium text-foreground hover:bg-muted"
                    >
                      View public listing
                    </Link>
                    <button
                      type="button"
                      onClick={() => router.push("/landlord/properties")}
                      className="rounded-md bg-primary px-5 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
                    >
                      Done
                    </button>
                  </>
                )}
              </>
            )}
          </div>
        </div>
      </form>
    </div>
  );
}
