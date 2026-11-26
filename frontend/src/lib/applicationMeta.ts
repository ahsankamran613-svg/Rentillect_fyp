/**
 * Rentillect — Applicant Screening & Verification Metadata (Phase 3 / Modules 3 & 4)
 *
 * Centralizes Pakistani occupancy/income labels, PBS/SBP rent-to-income
 * context bands, verification document labels, and application pipeline stages.
 */

import type {
  ApplicationStatus,
  IncomeSource,
  OccupancyType,
  VerificationDocType,
  VerificationStatus,
} from "@/types";

export const OCCUPANCY_TYPE_OPTIONS: Array<{
  value: OccupancyType;
  label: string;
}> = [
  { value: "family", label: "Family" },
  { value: "bachelors", label: "Working bachelors" },
  { value: "students", label: "Students" },
  { value: "individual", label: "Single individual" },
];

export const INCOME_SOURCE_OPTIONS: Array<{
  value: IncomeSource;
  label: string;
  placeholder: string;
}> = [
  {
    value: "salaried",
    label: "Salaried employee",
    placeholder: "e.g. Systems Limited, Jazz, Government Dept.",
  },
  {
    value: "business",
    label: "Business owner",
    placeholder: "e.g. Al-Fatah Traders, Registered Firm Name",
  },
  {
    value: "freelancer",
    label: "Freelancer / remote contractor",
    placeholder: "e.g. Upwork / Direct US Client / Software Consultant",
  },
  {
    value: "student_sponsored",
    label: "Student (parent / sponsor funded)",
    placeholder: "e.g. NUST H-12, LUMS, FAST Islamabad",
  },
];

export const VERIFICATION_DOC_META: Record<
  VerificationDocType,
  {
    title: string;
    subtitle: string;
    requiredForCnic: boolean;
    tips: string;
  }
> = {
  cnic_front: {
    title: "NADRA Smart CNIC — Front",
    subtitle: "Name, father or husband's name, 13-digit CNIC, and expiry date",
    requiredForCnic: true,
    tips: "Place card flat on a dark surface in natural light without camera flash.",
  },
  cnic_back: {
    title: "NADRA Smart CNIC — Back",
    subtitle: "Permanent address and CNIC number verification for Police filing",
    requiredForCnic: true,
    tips: "Ensure the permanent address text and QR/barcode are sharp and uncropped.",
  },
  income_proof: {
    title: "Income proof (optional)",
    subtitle: "Recent salary slip, 3-month bank statement, or sponsor proof",
    requiredForCnic: false,
    tips: "Upload only the relevant page; make sure your name and monthly salary/deposits are clearly readable.",
  },
};

export const PIPELINE_STAGES: Array<{
  key: Exclude<ApplicationStatus, "rejected" | "withdrawn">;
  label: string;
  description: string;
}> = [
  {
    key: "submitted",
    label: "Submitted",
    description: "Application & 2 witnesses recorded",
  },
  {
    key: "verifying_docs",
    label: "Verifying docs",
    description: "CNIC & income review underway",
  },
  {
    key: "shortlisted",
    label: "Shortlisted",
    description: "Identity verified for landlord review",
  },
  {
    key: "accepted",
    label: "Accepted",
    description: "Ready for lease drafting",
  },
];

export function getOccupancyTypeLabel(value: string): string {
  return (
    OCCUPANCY_TYPE_OPTIONS.find((item) => item.value === value)?.label ?? value
  );
}

export function getIncomeSourceLabel(value: string): string {
  return (
    INCOME_SOURCE_OPTIONS.find((item) => item.value === value)?.label ?? value
  );
}

export function getApplicationStatusLabel(status: ApplicationStatus): string {
  switch (status) {
    case "submitted":
      return "Submitted";
    case "verifying_docs":
      return "Verifying docs";
    case "shortlisted":
      return "Shortlisted";
    case "accepted":
      return "Accepted";
    case "rejected":
      return "Declined";
    case "withdrawn":
      return "Withdrawn";
  }
}

export function getVerificationStatusLabel(status: VerificationStatus): string {
  switch (status) {
    case "verified":
      return "Verified";
    case "flagged":
      return "Visual check needed";
    case "rejected":
      return "Rejected";
    case "pending":
      return "Pending";
  }
}

/**
 * Compute live PBS HIES / UN-Habitat / SBP rent-to-income bracket guidance
 * for tenant self-preview and landlord readiness chips.
 */
export function describeRentToIncome(
  rentAmount: number,
  monthlyIncome: number
): {
  percent: number | null;
  label: string;
  context: string;
  tone: "positive" | "neutral" | "caution";
} {
  if (!Number.isFinite(monthlyIncome) || monthlyIncome <= 0) {
    return {
      percent: null,
      label: "Income not stated",
      context: "Confirm household or sponsor support directly",
      tone: "caution",
    };
  }

  const ratio = rentAmount / monthlyIncome;
  const percent = Math.round(ratio * 100);

  if (ratio <= 0.3) {
    return {
      percent,
      label: `Rent is ${percent}% of your monthly income`,
      context: "comfortable range",
      tone: "positive",
    };
  }
  if (ratio <= 0.4) {
    return {
      percent,
      label: `Rent is ${percent}% of your monthly income`,
      context: "safe range (under 40%)",
      tone: "positive",
    };
  }
  if (ratio <= 0.5) {
    return {
      percent,
      label: `Rent is ${percent}% of your monthly income`,
      context: "moderate range (40%–50%)",
      tone: "neutral",
    };
  }
  if (ratio <= 0.65) {
    return {
      percent,
      label: `Rent is ${percent}% of your monthly income`,
      context: "higher range (50%–65%)",
      tone: "caution",
    };
  }
  return {
    percent,
    label: `Rent is ${percent}% of your monthly income`,
    context: "above 65% — confirm household or sponsor support",
    tone: "caution",
  };
}
