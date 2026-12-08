"use client";

/**
 * Rentillect — Edit Property Page (Phase 2 / Module 2)
 *
 * Loads an existing landlord listing and mounts the 4-step PropertyWizard in
 * edit mode, verifying the signed-in landlord owns the property.
 */

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Loader2 } from "lucide-react";

import { PropertyWizard } from "@/components/properties/PropertyWizard";
import { fetchPropertyById } from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import { useAuthStore } from "@/stores/useAuthStore";
import type { PropertyDetail } from "@/types";

export default function EditPropertyPage() {
  const params = useParams<{ id: string }>();
  const propertyId = params?.id;
  const profile = useAuthStore((s) => s.profile);

  const [property, setProperty] = useState<PropertyDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!propertyId) return;
    let active = true;

    (async () => {
      const {
        data: { session },
      } = await createClient().auth.getSession();
      const data = await fetchPropertyById(propertyId, session?.access_token);
      if (!active) return;
      if (profile?.id && data.owner_id !== profile.id) {
        setError("You can only edit property listings that belong to your account.");
      } else {
        setProperty(data);
      }
    })()
      .catch((err) => {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Unable to load this property."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [propertyId, profile?.id]);

  return (
    <div className="space-y-6">
      <header className="border-b border-border pb-5 space-y-2">
        <Link
          href="/landlord/properties"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-primary"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back to your properties
        </Link>
        <h1 className="font-heading text-2xl sm:text-[1.75rem] font-semibold text-foreground">
          Edit property listing
        </h1>
        <p className="text-sm text-muted-foreground">
          Changing the sector or locality automatically updates the local rent law for this area.
        </p>
      </header>

      {loading ? (
        <div className="flex items-center gap-2.5 py-12 text-sm text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin text-primary" />
          <span>Loading property details...</span>
        </div>
      ) : error || !property ? (
        <div className="rounded-lg border border-[var(--destructive)]/30 bg-card p-6 space-y-3">
          <p className="text-sm text-[var(--destructive-ink)]">{error || "Property not found."}</p>
          <Link
            href="/landlord/properties"
            className="inline-block rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[var(--primary-hover)] shadow-glow"
          >
            Return to properties
          </Link>
        </div>
      ) : (
        <PropertyWizard initialProperty={property} />
      )}
    </div>
  );
}
