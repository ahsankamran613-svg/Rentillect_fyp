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
      <header className="border-b border-[#D5DED8] pb-5 space-y-2">
        <Link
          href="/landlord/properties"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-[#4C5E56] hover:text-[#0F3D2E]"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back to your properties
        </Link>
        <h1 className="font-heading text-2xl font-semibold text-[#13201B]">
          Add a rental property
        </h1>
        <p className="text-sm text-[#4C5E56]">
          Specify Pakistani living specs, drop a map pin to auto-assign the governing rent act, and publish photos.
        </p>
      </header>

      <PropertyWizard />
    </div>
  );
}
