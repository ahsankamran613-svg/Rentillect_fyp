/**
 * Rentillect — Smart Lease AI Metadata & Redaction Helpers (Phase 5C / Module 6)
 *
 * Pure helpers powering the Smart Lease AI workbench:
 *   - Audit severity & overall verdict presentation metadata
 *   - PII redaction token parser (`[REDACTED_CNIC]`, `[LANDLORD_NAME]`, etc.)
 *     so anonymized lease clauses render visible redaction stamps
 *   - Clause index extractor (`"Clause 7"` -> `7`) for click-to-inspect jumping
 *   - Curated English & Roman Urdu Q&A starter prompts and quick search topics
 */

import type {
  AuditFinding,
  AuditFindingStatus,
  OverallAuditStatus,
} from "@/types";

export const AUDIT_OVERALL_META: Record<
  OverallAuditStatus,
  {
    label: string;
    badgeClass: string;
    barClass: string;
    scoreClass: string;
  }
> = {
  compliant: {
    label: "Follows local rent law",
    badgeClass:
      "border-[var(--jade)]/30 bg-[var(--jade-soft)] text-[var(--jade-ink)]",
    barClass: "bg-[var(--jade)]",
    scoreClass: "text-[var(--jade)]",
  },
  needs_review: {
    label: "Needs legal review",
    badgeClass:
      "border-[var(--brass)]/40 bg-[var(--brass-soft)] text-[var(--brass-ink)]",
    barClass: "bg-[var(--brass)]",
    scoreClass: "text-[var(--brass-ink)]",
  },
  high_risk: {
    label: "High legal risk",
    badgeClass:
      "border-[var(--destructive)]/35 bg-[var(--destructive-soft)] text-[var(--destructive-ink)]",
    barClass: "bg-[var(--destructive)]",
    scoreClass: "text-[var(--destructive)]",
  },
};

export const FINDING_STATUS_META: Record<
  AuditFindingStatus,
  {
    label: string;
    badgeClass: string;
    borderAccentClass: string;
  }
> = {
  violation: {
    label: "Law conflict",
    badgeClass:
      "border-[var(--destructive)]/35 bg-[var(--destructive-soft)] text-[var(--destructive-ink)]",
    borderAccentClass: "border-l-[var(--destructive)]",
  },
  warning: {
    label: "Risk warning",
    badgeClass:
      "border-[var(--brass)]/40 bg-[var(--brass-soft)] text-[var(--brass-ink)]",
    borderAccentClass: "border-l-[var(--brass)]",
  },
  compliant: {
    label: "Compliant",
    badgeClass:
      "border-[var(--jade)]/30 bg-[var(--jade-soft)] text-[var(--jade-ink)]",
    borderAccentClass: "border-l-[var(--jade)]",
  },
};

export const PII_TOKEN_LABELS: Record<string, string> = {
  "[REDACTED_CNIC]": "CNIC redacted",
  "[REDACTED_IBAN]": "IBAN redacted",
  "[REDACTED_PHONE]": "Phone redacted",
  "[REDACTED_EMAIL]": "Email redacted",
  "[REDACTED_ADDRESS]": "Address redacted",
  "[REDACTED_NAME]": "Name redacted",
  "[LANDLORD_NAME]": "Landlord",
  "[TENANT_NAME]": "Tenant",
};

const PII_TOKEN_REGEX =
  /(\[(?:REDACTED_(?:CNIC|IBAN|PHONE|EMAIL|ADDRESS|NAME)|LANDLORD_NAME|TENANT_NAME)\])/g;

export interface ClauseTextSegment {
  text: string;
  isRedacted: boolean;
  label?: string;
}

/**
 * Split an anonymized lease clause string into plain text and PII redaction stamp segments.
 */
export function tokenizeRedactedText(text: string): ClauseTextSegment[] {
  if (!text) return [];
  const parts = text.split(PII_TOKEN_REGEX);
  return parts
    .filter((part) => part.length > 0)
    .map((part) => {
      const label = PII_TOKEN_LABELS[part];
      if (label) {
        return { text: part, isRedacted: true, label };
      }
      return { text: part, isRedacted: false };
    });
}

/**
 * Count how many PII redaction tokens appear inside an anonymized clause string.
 */
export function countRedactedTokens(text: string): number {
  return tokenizeRedactedText(text).filter((seg) => seg.isRedacted).length;
}

/**
 * Extract a positive clause number from a reference like "Clause 7", "Section 12", or "Clause 3 - Security".
 */
export function extractClauseIndex(ref: string | null | undefined): number | null {
  if (!ref) return null;
  const match = ref.match(/\b(\d{1,3})\b/);
  if (!match) return null;
  const parsed = Number.parseInt(match[1], 10);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
}

/**
 * Tally findings by severity for the Statutory Health Dossier strip.
 */
export function summarizeFindings(findings: AuditFinding[]): {
  violations: number;
  warnings: number;
  compliant: number;
} {
  let violations = 0;
  let warnings = 0;
  let compliant = 0;
  for (const f of findings) {
    if (f.status === "violation") violations += 1;
    else if (f.status === "warning") warnings += 1;
    else compliant += 1;
  }
  return { violations, warnings, compliant };
}

/**
 * Normalize statutory section citations so bare numbers like "6" render as "Section 6".
 */
export function formatStatuteSection(
  section: string | null | undefined
): string | null {
  const cleaned = section?.trim();
  if (!cleaned) return null;
  if (/^\d+[A-Za-z0-9\-()]*$/.test(cleaned)) {
    return `Section ${cleaned}`;
  }
  return cleaned;
}

const PLAIN_CLAUSE_HEADINGS: Array<[RegExp, string]> = [
  [/demised\s+premises/i, "Property Details"],
  [/financial\s+schedule|escalation\s+terms/i, "Rent & Yearly Increase"],
  [/covenants/i, "Rules & Responsibilities"],
  [/preamble/i, "Parties & Date"],
];

/**
 * Turn dense legal PDF headings into plain Pakistani English section labels.
 */
export function formatClauseHeading(
  heading: string | null | undefined
): string | null {
  if (!heading) return null;
  const stripped = heading.replace(/^Clause\s+\d+\s*[:.\-–—]\s*/i, "").trim();
  if (!stripped) return null;
  for (const [pattern, replacement] of PLAIN_CLAUSE_HEADINGS) {
    if (pattern.test(stripped)) return replacement;
  }
  return stripped;
}

/**
 * Format cosine similarity (0..1) into a crisp percentage label (e.g., "89% match").
 */
export function formatSimilarityPct(similarity: number | null | undefined): string | null {
  if (typeof similarity !== "number" || !Number.isFinite(similarity)) return null;
  const clamped = Math.max(0, Math.min(1, similarity));
  return `${Math.round(clamped * 100)}% match`;
}

/**
 * Bilingual starter questions showcasing English + Roman Urdu legal grounding.
 */
export const BILINGUAL_QA_STARTERS: Array<{
  label: string;
  language: "English" | "Roman Urdu";
  question: string;
}> = [
  {
    label: "Utility cutoff protection",
    language: "Roman Urdu",
    question: "Kya malik makan kiraya late hone par bijli ya gas ka meter kat sakta hai?",
  },
  {
    label: "Security deposit refund",
    language: "Roman Urdu",
    question: "Lease khatam hone par security deposit kab aur kis shart par wapas milegi?",
  },
  {
    label: "Notice period & early exit",
    language: "English",
    question: "What is the required written notice period to vacate, and are there early termination penalties?",
  },
  {
    label: "Major vs minor repairs",
    language: "English",
    question: "Who is responsible for structural seepage, plumbing leaks, and routine appliance repairs?",
  },
];

/**
 * Quick topic chips for the Semantic Clause Highlighter search bar.
 */
export const SEMANTIC_SEARCH_TOPICS: Array<{ label: string; query: string }> = [
  { label: "Rent & increment", query: "monthly rent payment due date annual increase" },
  { label: "Security deposit", query: "security deposit refund deductions forfeiture" },
  { label: "Utilities & meters", query: "electricity gas water meter disconnection bills" },
  { label: "Notice & eviction", query: "termination notice period vacate eviction" },
  { label: "Repairs & upkeep", query: "maintenance structural repairs seepage painting" },
];
