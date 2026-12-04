/**
 * Rentillect — Parameterized Smart Lease AI Frontend Tests (Phase 5C / M5)
 *
 * Verifies PII redaction tokenization, clause index extraction, audit finding
 * severity tallies, similarity formatting, and bilingual Q&A starter coverage.
 */

import { describe, expect, it } from "vitest";
import {
  AUDIT_OVERALL_META,
  BILINGUAL_QA_STARTERS,
  countRedactedTokens,
  extractClauseIndex,
  FINDING_STATUS_META,
  formatClauseHeading,
  formatSimilarityPct,
  formatStatuteSection,
  SEMANTIC_SEARCH_TOPICS,
  summarizeClauseRedactions,
  summarizeFindings,
  tokenizeRedactedText,
} from "@/lib/leaseAiMeta";
import type { AuditFinding } from "@/types";

describe("Phase 5C Smart Lease AI helpers", () => {
  it.each([
    [
      "[TENANT_NAME] with CNIC [REDACTED_CNIC] pays rent to [REDACTED_IBAN].",
      3,
      ["Tenant", "CNIC redacted", "IBAN redacted"],
    ],
    [
      "Premises at [REDACTED_ADDRESS], contact [REDACTED_PHONE] or [REDACTED_EMAIL].",
      3,
      ["Address redacted", "Phone redacted", "Email redacted"],
    ],
    [
      "[LANDLORD_NAME] and witness [REDACTED_NAME] signed this agreement.",
      2,
      ["Landlord", "Name redacted"],
    ],
    ["Plain legal clause without personal identifiers.", 0, []],
  ])(
    "tokenizeRedactedText detects %i PII stamps cleanly",
    (input, expectedCount, expectedLabels) => {
      const segments = tokenizeRedactedText(input);
      const redacted = segments.filter((s) => s.isRedacted);
      expect(redacted).toHaveLength(expectedCount);
      expect(countRedactedTokens(input)).toBe(expectedCount);
      expect(redacted.map((s) => s.label)).toEqual(expectedLabels);
    }
  );

  it.each([
    ["Clause 7", 7],
    ["Clause 12: Utilities", 12],
    ["Section 3 — Notice", 3],
    ["Preamble", null],
    [null, null],
    ["", null],
  ])("extractClauseIndex(%s) === %s", (ref, expected) => {
    expect(extractClauseIndex(ref)).toBe(expected);
  });

  it.each([
    [0.914, "91% match"],
    [0.5, "50% match"],
    [1.2, "100% match"],
    [-0.1, "0% match"],
    [null, null],
    [undefined, null],
  ])("formatSimilarityPct(%s) === %s", (value, expected) => {
    expect(formatSimilarityPct(value)).toBe(expected);
  });

  it("summarizes audit findings accurately by severity", () => {
    const findings: AuditFinding[] = [
      {
        clause_ref: "Clause 2",
        clause_excerpt: "Disconnect electricity",
        statute_name: "Punjab Rented Premises Act, 2009",
        section_number: "Section 13",
        status: "violation",
        explanation: "Unlawful utility cutoff.",
        recommendation: "Remove clause.",
      },
      {
        clause_ref: "Clause 4",
        clause_excerpt: "25% rent increase",
        statute_name: "Islamabad Rent Restriction Ordinance, 2001",
        section_number: "Section 10",
        status: "warning",
        explanation: "Exceeds customary cap.",
        recommendation: "Cap at 10%.",
      },
      {
        clause_ref: "Clause 1",
        clause_excerpt: "11-month term",
        statute_name: "Registration Act, 1908",
        section_number: "Section 17",
        status: "compliant",
        explanation: "Exempt under 12 months.",
        recommendation: "No change needed.",
      },
    ];
    expect(summarizeFindings(findings)).toEqual({
      violations: 1,
      warnings: 1,
      compliant: 1,
    });
    expect(Object.keys(AUDIT_OVERALL_META)).toEqual([
      "compliant",
      "needs_review",
      "high_risk",
    ]);
    expect(Object.keys(FINDING_STATUS_META)).toEqual([
      "violation",
      "warning",
      "compliant",
    ]);
  });

  it("includes both English and Roman Urdu Q&A starters without Kiraya Nama jargon", () => {
    const langs = new Set(BILINGUAL_QA_STARTERS.map((s) => s.language));
    expect(langs.has("English")).toBe(true);
    expect(langs.has("Roman Urdu")).toBe(true);

    for (const starter of BILINGUAL_QA_STARTERS) {
      expect(starter.label.toLowerCase()).not.toContain("kiraya");
    }
    for (const topic of SEMANTIC_SEARCH_TOPICS) {
      expect(topic.label.toLowerCase()).not.toContain("kiraya");
    }
  });

  it("normalizes statutory section numbers and maps dense legal headings", () => {
    expect(formatStatuteSection("6")).toBe("Section 6");
    expect(formatStatuteSection("Section 6")).toBe("Section 6");
    expect(formatStatuteSection("")).toBeNull();
    expect(formatClauseHeading("Clause 1: Demised Premises")).toBe("Property Details");
    expect(formatClauseHeading("Clause 2: Financial Schedule & Escalation Terms")).toBe(
      "Rent & Yearly Increase"
    );
    expect(formatClauseHeading("Clause 3: Covenants")).toBe("Rules & Responsibilities");
  });

  it("summarizes scrubbed PII redactions across clauses grouped by category", () => {
    const stats = summarizeClauseRedactions([
      {
        anonymized_text:
          "[LANDLORD_NAME] (CNIC [REDACTED_CNIC]) and [TENANT_NAME] (CNIC [REDACTED_CNIC]).",
      },
      {
        anonymized_text:
          "Rent paid to [REDACTED_IBAN], contact [REDACTED_PHONE].",
      },
    ]);
    expect(stats.total).toBe(6);
    expect(stats.byCategory[0]).toEqual({
      token: "[REDACTED_CNIC]",
      label: "CNIC redacted",
      count: 2,
    });
    expect(stats.byCategory.map((c) => c.token)).toContain("[REDACTED_IBAN]");
    expect(stats.byCategory.map((c) => c.token)).toContain("[LANDLORD_NAME]");
  });
});
