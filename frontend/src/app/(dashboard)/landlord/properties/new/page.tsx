"use client";

/**
 * Rentillect — Add New Property Page (Phase 2 / Module 2)
 *
 * Hosts the 4-step Zod-validated property listing wizard for landlords.
 */

import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { PropertyWizard } from "@/components/properties/PropertyWizard";

export default function NewPropertyPage() {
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
          Add a rental property
        </h1>
        <p className="text-sm text-muted-foreground">
          Enter your property details, pin the location to match the local rent law, upload photos, and publish.
        </p>
      </header>

      <PropertyWizard />
    </div>
  );
}
