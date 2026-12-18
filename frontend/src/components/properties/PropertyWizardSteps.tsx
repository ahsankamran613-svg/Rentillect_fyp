"use client";

/**
 * Rentillect — Property Wizard Step Fieldsets (Phase 2 / Module 2)
 *
 * Modular form sections for Steps 1–3 of the Landlord Property Wizard:
 *   - StepSpecs: Property type, Marla/Kanal size, meters, occupancy preference
 *   - StepLocation: City -> Area selectors, auto-detected Legal Regime seal, MapPinPicker
 *   - StepTerms: PKR monthly rent, security/advance months, maintenance fee, amenities
 */

import dynamic from "next/dynamic";
import type { FieldErrors, UseFormRegister, UseFormSetValue, UseFormWatch } from "react-hook-form";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";

const MapPinPicker = dynamic(
  () => import("@/components/map/MapPinPicker").then((m) => m.MapPinPicker),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[280px] w-full items-center justify-center rounded-lg border border-transparent bg-muted/40 text-xs text-muted-foreground">
        Loading map picker...
      </div>
    ),
  }
);
import { formatPKR } from "@/lib/api";
import {
  AREA_UNIT_OPTIONS,
  ELECTRICITY_METER_OPTIONS,
  FURNISHING_OPTIONS,
  GOVT_HIRING_OPTIONS,
  METER_OPTIONS,
  OCCUPANCY_OPTIONS,
  PAKISTANI_AMENITIES,
  PROPERTY_TYPE_OPTIONS,
} from "@/lib/propertyMeta";
import type { PropertyWizardValues } from "@/lib/validators";
import type { Area, City } from "@/types";

const INPUT_CLASS =
  "w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20";

const LABEL_CLASS = "block text-xs font-medium text-muted-foreground mb-1.5";

interface StepProps {
  register: UseFormRegister<PropertyWizardValues>;
  errors: FieldErrors<PropertyWizardValues>;
  watch: UseFormWatch<PropertyWizardValues>;
  setValue: UseFormSetValue<PropertyWizardValues>;
}

export function StepSpecs({ register, errors, watch, setValue }: StepProps) {
  const furnishingStatus = watch("furnishing_status") ?? "unfurnished";
  const govtHiringMode = watch("govt_hiring_mode") ?? "not_eligible";

  return (
    <div className="space-y-6">
      <div>
        <label htmlFor="title" className={LABEL_CLASS}>
          Listing title
        </label>
        <input
          id="title"
          type="text"
          placeholder="10 Marla Upper Portion with Separate Meters in E-11/3"
          {...register("title")}
          className={INPUT_CLASS}
        />
        {errors.title && (
          <p className="mt-1 text-xs text-[var(--destructive)]">{errors.title.message}</p>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="property_type" className={LABEL_CLASS}>
            Property type
          </label>
          <select id="property_type" {...register("property_type")} className={INPUT_CLASS}>
            {PROPERTY_TYPE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="occupancy_preference" className={LABEL_CLASS}>
            Preferred tenants (Family / Bachelors / etc.)
          </label>
          <select
            id="occupancy_preference"
            {...register("occupancy_preference")}
            className={INPUT_CLASS}
          >
            {OCCUPANCY_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-4">
        <div>
          <label htmlFor="area_size" className={LABEL_CLASS}>
            Plot or covered size
          </label>
          <input
            id="area_size"
            type="number"
            step="0.25"
            min="0.25"
            {...register("area_size", { valueAsNumber: true })}
            className={`${INPUT_CLASS} tabular-nums`}
          />
          {errors.area_size && (
            <p className="mt-1 text-xs text-[var(--destructive)]">{errors.area_size.message}</p>
          )}
        </div>

        <div>
          <label htmlFor="area_unit" className={LABEL_CLASS}>
            Size unit
          </label>
          <select id="area_unit" {...register("area_unit")} className={INPUT_CLASS}>
            {AREA_UNIT_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="bedrooms" className={LABEL_CLASS}>
            Bedrooms
          </label>
          <input
            id="bedrooms"
            type="number"
            min="0"
            max="30"
            {...register("bedrooms", { valueAsNumber: true })}
            className={`${INPUT_CLASS} tabular-nums`}
          />
        </div>

        <div>
          <label htmlFor="bathrooms" className={LABEL_CLASS}>
            Bathrooms
          </label>
          <input
            id="bathrooms"
            type="number"
            min="0"
            max="30"
            {...register("bathrooms", { valueAsNumber: true })}
            className={`${INPUT_CLASS} tabular-nums`}
          />
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="electricity_meter" className={LABEL_CLASS}>
            Electricity meter (IESCO / LESCO / KE / PESCO)
          </label>
          <select
            id="electricity_meter"
            {...register("electricity_meter")}
            className={INPUT_CLASS}
          >
            {ELECTRICITY_METER_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="gas_meter" className={LABEL_CLASS}>
            Gas connection (SNGPL / SSGC)
          </label>
          <select id="gas_meter" {...register("gas_meter")} className={INPUT_CLASS}>
            {METER_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="space-y-2">
        <span className={LABEL_CLASS}>Furnishing status</span>
        <div className="grid gap-2.5 sm:grid-cols-3">
          {FURNISHING_OPTIONS.map((opt) => {
            const active = furnishingStatus === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => {
                  setValue("furnishing_status", opt.value, { shouldValidate: true });
                  setValue("is_furnished", opt.value === "furnished");
                }}
                aria-pressed={active}
                className={`rounded-lg border px-3.5 py-2.5 text-left text-sm font-medium transition-colors ${
                  active
                    ? "border-primary bg-[var(--primary-soft)] text-primary"
                    : "border-border bg-card text-foreground hover:bg-muted/60"
                }`}
              >
                {opt.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Government Hiring Eligibility (Pakistan AGPR / Treasury Direct Pay) */}
      <div className="rounded-lg border border-border bg-muted/30 p-4 space-y-3">
        <div className="space-y-0.5">
          <span className="block text-xs font-semibold text-foreground">
            Government Hiring eligibility (AGPR / Accountant General direct pay)
          </span>
          <p className="text-xs text-muted-foreground">
            Allow federal/provincial government employees (e.g. teachers, doctors, officers) whose rent is paid directly by the government treasury.
          </p>
        </div>

        <div className="grid gap-2.5 sm:grid-cols-3">
          {GOVT_HIRING_OPTIONS.map((opt) => {
            const active = govtHiringMode === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() =>
                  setValue("govt_hiring_mode", opt.value, { shouldValidate: true })
                }
                aria-pressed={active}
                className={`rounded-lg border p-3 text-left transition-colors ${
                  active
                    ? "border-[var(--jade)] bg-[var(--jade-soft)] text-[var(--jade-ink)]"
                    : "border-border bg-card text-foreground hover:bg-muted/60"
                }`}
              >
                <p className="text-xs font-semibold">{opt.label}</p>
                <p className="mt-0.5 text-[11px] opacity-80 leading-snug">
                  {opt.description}
                </p>
              </button>
            );
          })}
        </div>

        {govtHiringMode !== "not_eligible" && (
          <div className="grid gap-3 sm:grid-cols-3 pt-1">
            <div>
              <label htmlFor="govt_hiring_bps_min" className={LABEL_CLASS}>
                Min BPS grade (optional)
              </label>
              <input
                id="govt_hiring_bps_min"
                type="number"
                min={1}
                max={22}
                placeholder="e.g. 14"
                {...register("govt_hiring_bps_min")}
                className={`${INPUT_CLASS} tabular-nums`}
              />
              {errors.govt_hiring_bps_min && (
                <p className="mt-1 text-xs text-[var(--destructive)]">
                  {errors.govt_hiring_bps_min.message}
                </p>
              )}
            </div>
            <div>
              <label htmlFor="govt_hiring_bps_max" className={LABEL_CLASS}>
                Max BPS grade (optional)
              </label>
              <input
                id="govt_hiring_bps_max"
                type="number"
                min={1}
                max={22}
                placeholder="e.g. 20"
                {...register("govt_hiring_bps_max")}
                className={`${INPUT_CLASS} tabular-nums`}
              />
              {errors.govt_hiring_bps_max && (
                <p className="mt-1 text-xs text-[var(--destructive)]">
                  {errors.govt_hiring_bps_max.message}
                </p>
              )}
            </div>
            <div>
              <label htmlFor="govt_hiring_notes" className={LABEL_CLASS}>
                Hiring notes (optional)
              </label>
              <input
                id="govt_hiring_notes"
                type="text"
                placeholder="e.g. Assessment papers ready"
                {...register("govt_hiring_notes")}
                className={INPUT_CLASS}
              />
              {errors.govt_hiring_notes && (
                <p className="mt-1 text-xs text-[var(--destructive)]">
                  {errors.govt_hiring_notes.message}
                </p>
              )}
            </div>
          </div>
        )}
      </div>

      <div>
        <label htmlFor="description" className={LABEL_CLASS}>
          Property description
        </label>
        <textarea
          id="description"
          rows={4}
          placeholder="Describe layout, entrance independence, nearby markaz or school access, and house rules."
          {...register("description")}
          className={INPUT_CLASS}
        />
        {errors.description && (
          <p className="mt-1 text-xs text-[var(--destructive)]">{errors.description.message}</p>
        )}
      </div>
    </div>
  );
}

interface StepLocationProps extends StepProps {
  cities: City[];
  areas: Area[];
  loadingAreas: boolean;
  onCityChange: (cityId: number) => void;
  onAreaChange: (areaId: number) => void;
}

export function StepLocation({
  register,
  errors,
  watch,
  setValue,
  cities,
  areas,
  loadingAreas,
  onCityChange,
  onAreaChange,
}: StepLocationProps) {
  const cityId = watch("city_id");
  const areaId = watch("area_id");
  const latitude = watch("latitude");
  const longitude = watch("longitude");

  const selectedCity = cities.find((c) => c.id === cityId) ?? null;
  const selectedArea = areas.find((a) => a.id === areaId) ?? null;

  const focusLat = selectedArea?.center_lat ?? selectedCity?.center_lat ?? null;
  const focusLng = selectedArea?.center_lng ?? selectedCity?.center_lng ?? null;
  const focusZoom = selectedArea ? 14 : selectedCity ? 11.5 : 11;

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="city_id" className={LABEL_CLASS}>
            City
          </label>
          <select
            id="city_id"
            value={cityId || ""}
            onChange={(e) => onCityChange(Number(e.target.value))}
            className={INPUT_CLASS}
          >
            <option value="">Select city</option>
            {cities.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({c.province})
              </option>
            ))}
          </select>
          {errors.city_id && (
            <p className="mt-1 text-xs text-[var(--destructive)]">{errors.city_id.message}</p>
          )}
        </div>

        <div>
          <label htmlFor="area_id" className={LABEL_CLASS}>
            Sector, society, or cantonment
          </label>
          <select
            id="area_id"
            value={areaId || ""}
            disabled={!cityId || loadingAreas}
            onChange={(e) => onAreaChange(Number(e.target.value))}
            className={`${INPUT_CLASS} disabled:bg-background disabled:text-muted-foreground`}
          >
            <option value="">
              {loadingAreas ? "Loading sectors..." : "Select sector or locality"}
            </option>
            {areas.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
          {errors.area_id && (
            <p className="mt-1 text-xs text-[var(--destructive)]">{errors.area_id.message}</p>
          )}
        </div>
      </div>

      {selectedArea && (
        <JurisdictionSeal jurisdiction={selectedArea.jurisdiction} variant="panel" />
      )}

      <div>
        <label htmlFor="street_address" className={LABEL_CLASS}>
          Street address / block detail (optional)
        </label>
        <input
          id="street_address"
          type="text"
          placeholder="Street 14, Block C, near Markaz"
          {...register("street_address")}
          className={INPUT_CLASS}
        />
      </div>

      <div>
        <span className={LABEL_CLASS}>Pin exact location on map</span>
        <MapPinPicker
          latitude={latitude}
          longitude={longitude}
          focusLat={focusLat}
          focusLng={focusLng}
          focusZoom={focusZoom}
          onChange={(lat, lng) => {
            setValue("latitude", lat, { shouldDirty: true });
            setValue("longitude", lng, { shouldDirty: true });
          }}
        />
      </div>
    </div>
  );
}

export function StepTerms({
  register,
  errors,
  watch,
  setValue,
  isEditMode = false,
}: StepProps & { isEditMode?: boolean }) {
  const rentAmount = Number(watch("rent_amount") || 0);
  const securityMonths = Number(watch("security_deposit_months") || 0);
  const advanceMonths = Number(watch("advance_rent_months") || 0);
  const selectedAmenities = watch("amenities") || [];

  const toggleAmenity = (slug: string) => {
    if (selectedAmenities.includes(slug)) {
      setValue(
        "amenities",
        selectedAmenities.filter((a) => a !== slug),
        { shouldDirty: true }
      );
    } else {
      setValue("amenities", [...selectedAmenities, slug], { shouldDirty: true });
    }
  };

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="rent_amount" className={LABEL_CLASS}>
            Monthly rent (PKR)
          </label>
          <input
            id="rent_amount"
            type="number"
            min="3000"
            step="1000"
            {...register("rent_amount", { valueAsNumber: true })}
            className={`${INPUT_CLASS} tabular-nums`}
          />
          {errors.rent_amount && (
            <p className="mt-1 text-xs text-[var(--destructive)]">{errors.rent_amount.message}</p>
          )}
        </div>

        <div>
          <label htmlFor="society_maintenance_fee" className={LABEL_CLASS}>
            Society / building maintenance fee (PKR / month)
          </label>
          <input
            id="society_maintenance_fee"
            type="number"
            min="0"
            step="500"
            {...register("society_maintenance_fee", { valueAsNumber: true })}
            className={`${INPUT_CLASS} tabular-nums`}
          />
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div>
          <label htmlFor="security_deposit_months" className={LABEL_CLASS}>
            Security deposit (months)
          </label>
          <input
            id="security_deposit_months"
            type="number"
            min="0"
            max="12"
            {...register("security_deposit_months", { valueAsNumber: true })}
            className={`${INPUT_CLASS} tabular-nums`}
          />
        </div>

        <div>
          <label htmlFor="advance_rent_months" className={LABEL_CLASS}>
            Advance rent (months)
          </label>
          <input
            id="advance_rent_months"
            type="number"
            min="0"
            max="12"
            {...register("advance_rent_months", { valueAsNumber: true })}
            className={`${INPUT_CLASS} tabular-nums`}
          />
        </div>

        <div>
          <label htmlFor="available_from" className={LABEL_CLASS}>
            Available from
          </label>
          <input
            id="available_from"
            type="date"
            {...register("available_from")}
            className={INPUT_CLASS}
          />
        </div>
      </div>

      {rentAmount > 0 && (
        <div className="grid gap-px rounded-lg border border-border bg-border overflow-hidden sm:grid-cols-3">
          <div className="bg-background px-4 py-3">
            <p className="text-xs text-muted-foreground">Security deposit</p>
            <p className="font-heading text-base font-semibold tabular-nums text-foreground">
              {formatPKR(rentAmount * securityMonths)}
            </p>
          </div>
          <div className="bg-background px-4 py-3">
            <p className="text-xs text-muted-foreground">Advance rent</p>
            <p className="font-heading text-base font-semibold tabular-nums text-foreground">
              {formatPKR(rentAmount * advanceMonths)}
            </p>
          </div>
          <div className="bg-background px-4 py-3">
            <p className="text-xs text-muted-foreground">Total move-in upfront</p>
            <p className="font-heading text-base font-semibold tabular-nums text-primary">
              {formatPKR(rentAmount * (securityMonths + advanceMonths))}
            </p>
          </div>
        </div>
      )}

      <div>
        <span className={LABEL_CLASS}>Property amenities</span>
        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
          {PAKISTANI_AMENITIES.map((amenity) => {
            const checked = selectedAmenities.includes(amenity.slug);
            return (
              <button
                key={amenity.slug}
                type="button"
                onClick={() => toggleAmenity(amenity.slug)}
                aria-pressed={checked}
                className={`rounded-md border px-3 py-2 text-left text-xs font-medium transition-colors ${
                  checked
                    ? "border-transparent bg-[var(--primary-soft)] text-primary"
                    : "border-border bg-card text-muted-foreground hover:bg-background"
                }`}
              >
                {amenity.label}
              </button>
            );
          })}
        </div>
      </div>

      {isEditMode ? (
        <div>
          <label htmlFor="status" className={LABEL_CLASS}>
            Listing visibility
          </label>
          <select id="status" {...register("status")} className={INPUT_CLASS}>
            <option value="active">Active (visible in public search and map)</option>
            <option value="draft">Draft (only visible in your landlord workspace)</option>
          </select>
        </div>
      ) : (
        <p className="rounded-md border border-[var(--divider)] bg-background px-3.5 py-2.5 text-xs text-muted-foreground">
          Your listing will be saved privately as a draft first so you can upload
          property photos in the next step before publishing it publicly.
        </p>
      )}
    </div>
  );
}
