"use client";

/**
 * Rentillect — Admin Master Data Catalog Console (Phase 7 / Screen 3 of 3)
 *
 * Manages live platform reference catalogs:
 *   1. Verified Pakistani Technicians (`vendors`) — immediately used by Module 8
 *   2. Statutory Rental Law Provisions (`rental_law_provisions`) — automatically
 *      re-embeds into Supabase `pgvector(768)` via Modal `/embed` on create/edit.
 */

import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  BookOpenCheck,
  CheckCircle2,
  Cpu,
  Loader2,
  Pencil,
  Plus,
  Trash2,
  Wrench,
} from "lucide-react";

import { JurisdictionSeal } from "@/components/properties/JurisdictionSeal";
import {
  createAdminLaw,
  createAdminVendor,
  deleteAdminLaw,
  deleteAdminVendor,
  fetchAdminLaws,
  fetchAdminVendors,
  fetchCities,
  formatPKR,
  updateAdminLaw,
  updateAdminVendor,
} from "@/lib/api";
import { MAINTENANCE_CATEGORY_META } from "@/lib/phase6Meta";
import {
  JURISDICTION_FILTER_OPTIONS,
  LAW_CATEGORY_META,
  parseServiceAreasInput,
} from "@/lib/phase7Meta";
import { createClient } from "@/lib/supabase/client";
import type {
  AdminLawProvision,
  AdminVendor,
  City,
  LawCategory,
  LegalJurisdiction,
  MaintenanceCategory,
} from "@/types";

type CatalogTab = "vendors" | "laws";

const SPECIALTIES = Object.keys(
  MAINTENANCE_CATEGORY_META
) as MaintenanceCategory[];
const LAW_CATEGORIES = Object.keys(LAW_CATEGORY_META) as LawCategory[];

export function AdminCatalogConsole() {
  const [tab, setTab] = useState<CatalogTab>("vendors");
  const [cities, setCities] = useState<City[]>([]);
  const [vendors, setVendors] = useState<AdminVendor[]>([]);
  const [laws, setLaws] = useState<AdminLawProvision[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  // Filters
  const [vendorCityFilter, setVendorCityFilter] = useState<string>("all");
  const [lawJurisdictionFilter, setLawJurisdictionFilter] =
    useState<string>("all");

  // Vendor form state
  const [editingVendorId, setEditingVendorId] = useState<string | null>(null);
  const [vName, setVName] = useState("");
  const [vPhone, setVPhone] = useState("");
  const [vSpecialty, setVSpecialty] =
    useState<MaintenanceCategory>("plumbing");
  const [vCityId, setVCityId] = useState<number>(1);
  const [vAreas, setVAreas] = useState("");
  const [vFee, setVFee] = useState("1200");
  const [vRating, setVRating] = useState("4.6");
  const [vAvailable, setVAvailable] = useState(true);
  const [savingVendor, setSavingVendor] = useState(false);

  // Law form state
  const [editingLawId, setEditingLawId] = useState<number | null>(null);
  const [lJurisdiction, setLJurisdiction] =
    useState<LegalJurisdiction>("punjab");
  const [lStatute, setLStatute] = useState("");
  const [lSection, setLSection] = useState("");
  const [lTitle, setLTitle] = useState("");
  const [lCategory, setLCategory] = useState<LawCategory>("rent_increase");
  const [lContent, setLContent] = useState("");
  const [lPrecedent, setLPrecedent] = useState(false);
  const [savingLaw, setSavingLaw] = useState(false);

  // Inline delete confirmation states
  const [confirmDeleteVendorId, setConfirmDeleteVendorId] = useState<string | null>(null);
  const [confirmDeleteLawId, setConfirmDeleteLawId] = useState<number | null>(null);

  const getToken = useCallback(async (): Promise<string | null> => {
    const supabase = createClient();
    const {
      data: { session },
    } = await supabase.auth.getSession();
    return session?.access_token ?? null;
  }, []);

  useEffect(() => {
    fetchCities()
      .then((rows) => {
        setCities(rows);
        if (rows[0]) setVCityId(rows[0].id);
      })
      .catch(() => {});
  }, []);

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const token = await getToken();
      if (!token) {
        setError("Your session has expired. Please sign in again.");
        return;
      }
      if (tab === "vendors") {
        const rows = await fetchAdminVendors(token, {
          city_id:
            vendorCityFilter === "all" ? undefined : Number(vendorCityFilter),
        });
        setVendors(rows);
      } else {
        const rows = await fetchAdminLaws(token, {
          jurisdiction: lawJurisdictionFilter,
        });
        setLaws(rows);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not load master catalog."
      );
    } finally {
      setLoading(false);
    }
  }, [getToken, lawJurisdictionFilter, tab, vendorCityFilter]);

  useEffect(() => {
    loadCatalog();
  }, [loadCatalog]);

  function resetVendorForm() {
    setEditingVendorId(null);
    setVName("");
    setVPhone("");
    setVSpecialty("plumbing");
    setVAreas("");
    setVFee("1200");
    setVRating("4.6");
    setVAvailable(true);
  }

  function startEditVendor(v: AdminVendor) {
    setEditingVendorId(v.id);
    setVName(v.name);
    setVPhone(v.phone);
    setVSpecialty(v.specialty);
    setVCityId(v.city_id);
    setVAreas(v.service_areas.join(", "));
    setVFee(String(v.visit_fee_pkr));
    setVRating(String(v.rating));
    setVAvailable(v.is_available);
  }

  async function handleSaveVendor(e: React.FormEvent) {
    e.preventDefault();
    setSavingVendor(true);
    setError(null);
    setBanner(null);
    try {
      const token = await getToken();
      if (!token) {
        setError("Your session has expired. Please sign in again.");
        return;
      }
      const parsedFee = Number(vFee);
      const visitFeePkr =
        vFee.trim() === "" || !Number.isFinite(parsedFee)
          ? 1000
          : Math.max(0, parsedFee);
      const parsedRating = Number(vRating);
      const ratingVal =
        vRating.trim() === "" || !Number.isFinite(parsedRating)
          ? 4.5
          : Math.min(5, Math.max(1, parsedRating));
      const payload = {
        name: vName.trim(),
        phone: vPhone.trim(),
        specialty: vSpecialty,
        city_id: Number(vCityId),
        service_areas: parseServiceAreasInput(vAreas),
        visit_fee_pkr: visitFeePkr,
        rating: ratingVal,
        is_available: vAvailable,
      };
      if (editingVendorId) {
        const updated = await updateAdminVendor(
          token,
          editingVendorId,
          payload
        );
        setVendors((prev) =>
          prev.map((v) => (v.id === updated.id ? updated : v))
        );
        setBanner(`Updated technician "${updated.name}".`);
      } else {
        const created = await createAdminVendor(token, payload);
        setVendors((prev) => [created, ...prev]);
        setBanner(
          `Added technician "${created.name}" — now active in Module 8 maintenance matching.`
        );
      }
      resetVendorForm();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not save technician."
      );
    } finally {
      setSavingVendor(false);
    }
  }

  async function handleDeleteVendor(vendorId: string) {
    setError(null);
    setBanner(null);
    try {
      const token = await getToken();
      if (!token) {
        setError("Your session has expired. Please sign in again.");
        return;
      }
      await deleteAdminVendor(token, vendorId);
      setVendors((prev) => prev.filter((v) => v.id !== vendorId));
      setConfirmDeleteVendorId(null);
      setBanner("Technician removed from catalog.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not delete technician."
      );
    }
  }

  function resetLawForm() {
    setEditingLawId(null);
    setLJurisdiction("punjab");
    setLStatute("");
    setLSection("");
    setLTitle("");
    setLCategory("rent_increase");
    setLContent("");
    setLPrecedent(false);
  }

  function startEditLaw(law: AdminLawProvision) {
    setEditingLawId(law.id);
    setLJurisdiction(law.jurisdiction);
    setLStatute(law.statute_name);
    setLSection(law.section_number);
    setLTitle(law.title);
    setLCategory(law.category);
    setLContent(law.content);
    setLPrecedent(law.is_precedent);
  }

  async function handleSaveLaw(e: React.FormEvent) {
    e.preventDefault();
    setSavingLaw(true);
    setError(null);
    setBanner(null);
    try {
      const token = await getToken();
      if (!token) {
        setError("Your session has expired. Please sign in again.");
        return;
      }
      const payload = {
        jurisdiction: lJurisdiction,
        statute_name: lStatute.trim(),
        section_number: lSection.trim(),
        title: lTitle.trim(),
        category: lCategory,
        content: lContent.trim(),
        is_precedent: lPrecedent,
      };
      if (editingLawId !== null) {
        const updated = await updateAdminLaw(token, editingLawId, payload);
        setLaws((prev) => prev.map((l) => (l.id === updated.id ? updated : l)));
        setBanner(
          `Updated ${updated.statute_name} Sec. ${updated.section_number} and synced pgvector embedding via Modal.`
        );
      } else {
        const created = await createAdminLaw(token, payload);
        setLaws((prev) => [created, ...prev]);
        setBanner(
          `Added ${created.statute_name} Sec. ${created.section_number} and embedded into pgvector via Modal.`
        );
      }
      resetLawForm();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not save and embed legal provision."
      );
    } finally {
      setSavingLaw(false);
    }
  }

  async function handleDeleteLaw(lawId: number) {
    setError(null);
    setBanner(null);
    try {
      const token = await getToken();
      if (!token) {
        setError("Your session has expired. Please sign in again.");
        return;
      }
      await deleteAdminLaw(token, lawId);
      setLaws((prev) => prev.filter((l) => l.id !== lawId));
      setConfirmDeleteLawId(null);
      setBanner("Legal provision removed from catalog.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not delete legal provision."
      );
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-5">
        <div className="space-y-1">
          <h1 className="font-heading text-2xl font-semibold text-foreground">
            Master catalog
          </h1>
          <p className="text-sm text-muted-foreground">
            Maintain verified Pakistani maintenance technicians and statutory
            rental law provisions powering Smart Lease AI.
          </p>
        </div>

        <div className="flex items-center rounded-md border border-border bg-white p-1">
          <button
            type="button"
            onClick={() => setTab("vendors")}
            className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-xs font-medium ${
              tab === "vendors"
                ? "bg-primary text-white"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            <Wrench className="h-3.5 w-3.5" aria-hidden="true" />
            Verified technicians
          </button>
          <button
            type="button"
            onClick={() => setTab("laws")}
            className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-xs font-medium ${
              tab === "laws"
                ? "bg-primary text-white"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            <BookOpenCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Statutory rental laws
          </button>
        </div>
      </header>

      {error && (
        <div className="flex items-start gap-2.5 rounded-md border border-[var(--destructive)]/30 bg-[var(--destructive-soft)] px-4 py-3 text-xs text-[var(--destructive-ink)]">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {banner && (
        <div className="flex items-center justify-between gap-3 rounded-md border border-primary/25 bg-[var(--primary-soft)] px-4 py-2.5 text-xs text-primary">
          <span className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            {banner}
          </span>
          <button
            type="button"
            onClick={() => setBanner(null)}
            className="hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {tab === "vendors" ? (
        <div className="grid gap-6 lg:grid-cols-12 items-start">
          {/* Left 7 Cols: Vendor Directory */}
          <section className="lg:col-span-7 rounded-lg border border-border bg-white overflow-hidden">
            <div className="border-b border-[var(--divider)] bg-background px-4 py-3 flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-foreground">
                Technician directory ({vendors.length})
              </span>
              <select
                value={vendorCityFilter}
                onChange={(e) => setVendorCityFilter(e.target.value)}
                aria-label="Filter technicians by city"
                className="rounded border border-input bg-white px-2.5 py-1 text-xs text-foreground"
              >
                <option value="all">All cities</option>
                {cities.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>

            {loading ? (
              <div className="flex items-center justify-center py-12 text-xs text-muted-foreground gap-2">
                <Loader2 className="h-4 w-4 animate-spin text-primary" />
                Loading technicians...
              </div>
            ) : vendors.length === 0 ? (
              <div className="p-8 text-center text-xs text-muted-foreground">
                No verified technicians found for this filter.
              </div>
            ) : (
              <ul className="divide-y divide-[var(--divider)]">
                {vendors.map((v) => (
                  <li
                    key={v.id}
                    className="px-4 py-3.5 flex flex-wrap items-start justify-between gap-3 text-xs"
                  >
                    <div className="space-y-1 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-semibold text-foreground">{v.name}</p>
                        <span className="rounded border border-border bg-background px-2 py-0.5 text-[11px] text-muted-foreground">
                          {MAINTENANCE_CATEGORY_META[v.specialty]?.label ||
                            v.specialty}
                        </span>
                        {!v.is_available && (
                          <span className="rounded border border-[var(--brass)]/35 bg-[var(--brass-soft)] px-2 py-0.5 text-[11px] text-[var(--brass-ink)]">
                            Unavailable
                          </span>
                        )}
                      </div>
                      <p className="text-muted-foreground tabular-nums">
                        {v.phone} · {v.city_name || `City #${v.city_id}`} ·{" "}
                        {formatPKR(v.visit_fee_pkr)} visit · {v.rating.toFixed(1)}
                        /5
                      </p>
                      {v.service_areas.length > 0 && (
                        <p className="text-[11px] text-muted-foreground">
                          Sectors: {v.service_areas.join(", ")}
                        </p>
                      )}
                    </div>

                    <div className="flex items-center gap-1.5 shrink-0">
                      <button
                        type="button"
                        onClick={() => startEditVendor(v)}
                        className="rounded border border-input p-1.5 text-muted-foreground hover:border-primary hover:text-primary"
                        aria-label={`Edit ${v.name}`}
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </button>
                      {confirmDeleteVendorId === v.id ? (
                        <div className="flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => void handleDeleteVendor(v.id)}
                            className="rounded bg-[var(--destructive)] px-2 py-1 text-[11px] font-medium text-white hover:bg-[var(--destructive)]"
                          >
                            Confirm
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteVendorId(null)}
                            className="rounded border border-input px-2 py-1 text-[11px] text-muted-foreground hover:text-foreground"
                          >
                            Cancel
                          </button>
                        </div>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteVendorId(v.id)}
                          className="rounded border border-input p-1.5 text-muted-foreground hover:border-[var(--destructive)] hover:text-[var(--destructive)]"
                          aria-label={`Delete ${v.name}`}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>

          {/* Right 5 Cols: Add / Edit Technician Form */}
          <form
            onSubmit={handleSaveVendor}
            className="lg:col-span-5 rounded-lg border border-border bg-white p-5 space-y-4"
          >
            <div className="flex items-center justify-between border-b border-[var(--divider)] pb-3">
              <h2 className="font-heading text-sm font-semibold text-foreground">
                {editingVendorId ? "Edit technician" : "Add verified technician"}
              </h2>
              {editingVendorId && (
                <button
                  type="button"
                  onClick={resetVendorForm}
                  className="text-xs text-muted-foreground hover:text-foreground"
                >
                  Cancel edit
                </button>
              )}
            </div>

            <div className="space-y-3 text-xs">
              <div className="space-y-1">
                <label className="font-semibold text-foreground">
                  Business or technician name
                </label>
                <input
                  required
                  type="text"
                  value={vName}
                  onChange={(e) => setVName(e.target.value)}
                  placeholder="e.g. Margalla Waterproofing & Seepage Experts"
                  className="w-full rounded-md border border-input px-3 py-2 text-foreground focus:border-primary focus:outline-none"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <label className="font-semibold text-foreground">Mobile</label>
                  <input
                    required
                    type="text"
                    value={vPhone}
                    onChange={(e) => setVPhone(e.target.value)}
                    placeholder="+923001234567"
                    className="w-full rounded-md border border-input px-3 py-2 text-foreground focus:border-primary focus:outline-none"
                  />
                </div>
                <div className="space-y-1">
                  <label className="font-semibold text-foreground">City</label>
                  <select
                    value={vCityId}
                    onChange={(e) => setVCityId(Number(e.target.value))}
                    className="w-full rounded-md border border-input bg-white px-3 py-2 text-foreground"
                  >
                    {cities.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <div className="space-y-1 sm:col-span-3">
                  <label className="font-semibold text-foreground">
                    Specialty
                  </label>
                  <select
                    value={vSpecialty}
                    onChange={(e) =>
                      setVSpecialty(e.target.value as MaintenanceCategory)
                    }
                    className="w-full rounded-md border border-input bg-white px-3 py-2 text-foreground"
                  >
                    {SPECIALTIES.map((sp) => (
                      <option key={sp} value={sp}>
                        {MAINTENANCE_CATEGORY_META[sp].label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1 sm:col-span-2">
                  <label className="font-semibold text-foreground">
                    Visit fee (PKR)
                  </label>
                  <input
                    type="number"
                    min="0"
                    step="100"
                    value={vFee}
                    onChange={(e) => setVFee(e.target.value)}
                    className="w-full rounded-md border border-input px-3 py-2 tabular-nums text-foreground"
                  />
                </div>
                <div className="space-y-1">
                  <label className="font-semibold text-foreground">Rating</label>
                  <input
                    type="number"
                    min="1"
                    max="5"
                    step="0.1"
                    value={vRating}
                    onChange={(e) => setVRating(e.target.value)}
                    className="w-full rounded-md border border-input px-3 py-2 tabular-nums text-foreground"
                  />
                </div>
              </div>

              <div className="space-y-1">
                <label className="font-semibold text-foreground">
                  Service sectors (comma-separated)
                </label>
                <input
                  type="text"
                  value={vAreas}
                  onChange={(e) => setVAreas(e.target.value)}
                  placeholder="Rawalpindi Cantt, Chaklala Scheme III, Saddar Cantt"
                  className="w-full rounded-md border border-input px-3 py-2 text-foreground focus:border-primary focus:outline-none"
                />
              </div>

              <label className="flex items-center gap-2 pt-1 text-foreground cursor-pointer">
                <input
                  type="checkbox"
                  checked={vAvailable}
                  onChange={(e) => setVAvailable(e.target.checked)}
                  className="h-3.5 w-3.5 accent-primary"
                />
                <span>Available for immediate Module 8 ticket dispatch</span>
              </label>
            </div>

            <button
              type="submit"
              disabled={savingVendor}
              className="w-full inline-flex items-center justify-center gap-2 rounded-md bg-primary px-4 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] disabled:opacity-60"
            >
              {savingVendor ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Plus className="h-3.5 w-3.5" />
              )}
              {editingVendorId ? "Save technician changes" : "Add technician"}
            </button>
          </form>
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12 items-start">
          {/* Left 7 Cols: Statutory Law Corpus */}
          <section className="lg:col-span-7 rounded-lg border border-border bg-white overflow-hidden">
            <div className="border-b border-[var(--divider)] bg-background px-4 py-3 flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-foreground">
                Statutory provisions ({laws.length})
              </span>
              <select
                value={lawJurisdictionFilter}
                onChange={(e) => setLawJurisdictionFilter(e.target.value)}
                aria-label="Filter laws by jurisdiction"
                className="rounded border border-input bg-white px-2.5 py-1 text-xs text-foreground"
              >
                <option value="all">All 6 jurisdictions + Federal</option>
                {JURISDICTION_FILTER_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            {loading ? (
              <div className="flex items-center justify-center py-12 text-xs text-muted-foreground gap-2">
                <Loader2 className="h-4 w-4 animate-spin text-primary" />
                Loading legal corpus...
              </div>
            ) : laws.length === 0 ? (
              <div className="p-8 text-center text-xs text-muted-foreground">
                No statutory provisions found for this jurisdiction filter.
              </div>
            ) : (
              <ul className="divide-y divide-[var(--divider)] max-h-[680px] overflow-y-auto">
                {laws.map((law) => (
                  <li key={law.id} className="px-4 py-3.5 space-y-2 text-xs">
                    <div className="flex items-start justify-between gap-2">
                      <div className="space-y-1 min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <JurisdictionSeal
                            jurisdiction={law.jurisdiction}
                          />
                          <span className="font-semibold text-foreground">
                            {law.statute_name} — Sec. {law.section_number}
                          </span>
                          {law.has_embedding && (
                            <span className="inline-flex items-center gap-1 rounded border border-primary/25 bg-[var(--primary-soft)] px-1.5 py-0.5 text-[10px] font-medium text-primary">
                              <Cpu className="h-2.5 w-2.5" />
                              pgvector synced
                            </span>
                          )}
                        </div>
                        <p className="font-medium text-foreground">
                          {law.title}
                        </p>
                      </div>

                      <div className="flex items-center gap-1.5 shrink-0">
                        <button
                          type="button"
                          onClick={() => startEditLaw(law)}
                          className="rounded border border-input p-1.5 text-muted-foreground hover:border-primary hover:text-primary"
                          aria-label={`Edit ${law.statute_name} ${law.section_number}`}
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                        {confirmDeleteLawId === law.id ? (
                          <div className="flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => void handleDeleteLaw(law.id)}
                              className="rounded bg-[var(--destructive)] px-2 py-1 text-[11px] font-medium text-white hover:bg-[var(--destructive)]"
                            >
                              Confirm
                            </button>
                            <button
                              type="button"
                              onClick={() => setConfirmDeleteLawId(null)}
                              className="rounded border border-input px-2 py-1 text-[11px] text-muted-foreground hover:text-foreground"
                            >
                              Cancel
                            </button>
                          </div>
                        ) : (
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteLawId(law.id)}
                            className="rounded border border-input p-1.5 text-muted-foreground hover:border-[var(--destructive)] hover:text-[var(--destructive)]"
                            aria-label={`Delete ${law.statute_name} ${law.section_number}`}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>
                    </div>

                    <p className="text-muted-foreground leading-relaxed line-clamp-3">
                      {law.content}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </section>

          {/* Right 5 Cols: Add / Edit Legal Provision with Live Modal Embedding */}
          <form
            onSubmit={handleSaveLaw}
            className="lg:col-span-5 rounded-lg border border-border bg-white p-5 space-y-4"
          >
            <div className="flex items-center justify-between border-b border-[var(--divider)] pb-3">
              <div>
                <h2 className="font-heading text-sm font-semibold text-foreground">
                  {editingLawId !== null
                    ? "Edit statutory provision"
                    : "Add statutory provision"}
                </h2>
                <p className="text-[11px] text-muted-foreground">
                  Automatically embeds via Modal `/embed` into Supabase pgvector
                </p>
              </div>
              {editingLawId !== null && (
                <button
                  type="button"
                  onClick={resetLawForm}
                  className="text-xs text-muted-foreground hover:text-foreground"
                >
                  Cancel edit
                </button>
              )}
            </div>

            <div className="space-y-3 text-xs">
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <label className="font-semibold text-foreground">
                    Jurisdiction
                  </label>
                  <select
                    value={lJurisdiction}
                    onChange={(e) =>
                      setLJurisdiction(e.target.value as LegalJurisdiction)
                    }
                    className="w-full rounded-md border border-input bg-white px-3 py-2 text-foreground"
                  >
                    {JURISDICTION_FILTER_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1">
                  <label className="font-semibold text-foreground">
                    Category
                  </label>
                  <select
                    value={lCategory}
                    onChange={(e) =>
                      setLCategory(e.target.value as LawCategory)
                    }
                    className="w-full rounded-md border border-input bg-white px-3 py-2 text-foreground"
                  >
                    {LAW_CATEGORIES.map((cat) => (
                      <option key={cat} value={cat}>
                        {LAW_CATEGORY_META[cat].label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <div className="space-y-1 sm:col-span-2">
                  <label className="font-semibold text-foreground">
                    Statute name
                  </label>
                  <input
                    required
                    type="text"
                    value={lStatute}
                    onChange={(e) => setLStatute(e.target.value)}
                    placeholder="e.g. Punjab Rented Premises Act, 2009"
                    className="w-full rounded-md border border-input px-3 py-2 text-foreground focus:border-primary focus:outline-none"
                  />
                </div>

                <div className="space-y-1">
                  <label className="font-semibold text-foreground">Section</label>
                  <input
                    required
                    type="text"
                    value={lSection}
                    onChange={(e) => setLSection(e.target.value)}
                    placeholder="e.g. 12(1)"
                    className="w-full rounded-md border border-input px-3 py-2 text-foreground focus:border-primary focus:outline-none"
                  />
                </div>
              </div>

              <div className="space-y-1">
                <label className="font-semibold text-foreground">
                  Section heading
                </label>
                <input
                  required
                  type="text"
                  value={lTitle}
                  onChange={(e) => setLTitle(e.target.value)}
                  placeholder="e.g. Obligations of landlord regarding structural repair"
                  className="w-full rounded-md border border-input px-3 py-2 text-foreground focus:border-primary focus:outline-none"
                />
              </div>

              <div className="space-y-1">
                <label className="font-semibold text-foreground">
                  Statutory text (min 20 characters)
                </label>
                <textarea
                  required
                  rows={5}
                  value={lContent}
                  onChange={(e) => setLContent(e.target.value)}
                  placeholder="Paste verbatim statutory section text or Supreme Court precedent summary..."
                  className="w-full rounded-md border border-input px-3 py-2 text-foreground leading-relaxed focus:border-primary focus:outline-none"
                />
              </div>

              <label className="flex items-center gap-2 text-foreground cursor-pointer">
                <input
                  type="checkbox"
                  checked={lPrecedent}
                  onChange={(e) => setLPrecedent(e.target.checked)}
                  className="h-3.5 w-3.5 accent-primary"
                />
                <span>Supreme Court or High Court judicial precedent</span>
              </label>
            </div>

            <button
              type="submit"
              disabled={savingLaw}
              className="w-full inline-flex items-center justify-center gap-2 rounded-md bg-primary px-4 py-2 text-xs font-medium text-white hover:bg-[var(--primary-hover)] disabled:opacity-60"
            >
              {savingLaw ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Cpu className="h-3.5 w-3.5" />
              )}
              {editingLawId !== null
                ? "Save and re-embed provision"
                : "Save and embed provision"}
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
