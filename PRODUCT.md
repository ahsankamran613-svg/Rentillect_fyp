# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Pakistani Landlords:** Residential property owners managing listings, screening tenant applications, verifying CNIC/ownership documents, drafting compliant Kiraya Namas, tracking PKR rent receipts, and approving maintenance repairs.
- **Pakistani Tenants:** Renters searching verified properties across Pakistani cities, submitting applications and CNIC/income proofs, signing flexible-term leases, asking bilingual (English / Roman Urdu) legal questions, uploading rent slips, and logging repair tickets.
- **Platform Administrators (Mediation & Governance):** Moderators reviewing escalated rental disputes, verifying property catalogs, and governing platform compliance across Pakistan's statutory rental regimes.

## Product Purpose

Rentillect is an AI-powered Pakistani property rental lifecycle and legal compliance platform. It replaces fragmented, informal rental paperwork and unverified listings with a single auditable digital ledger spanning property discovery, identity verification, jurisdiction-aware lease drafting, AI compliance auditing, rent/utility handover tracking, autonomous maintenance triage, and dispute mediation.

## Positioning

Unlike generic real-estate classifieds, Rentillect embeds Pakistan's **6 statutory rental jurisdictions** directly into every listing, lease, and AI audit—covering **Punjab**, **Sindh**, **ICT Islamabad**, **Khyber Pakhtunkhwa**, **Balochistan**, and **Cantonment Boards**—paired with bilingual (English and Roman Urdu) RAG lease intelligence and PII-redacted legal analysis.

## Operating Context

- **9 Integrated Lifecycle Modules:**
  1. Public Property Discovery & Interactive MapLibre Atlas
  2. Dual-Role Auth & Institutional Workspace (Landlord / Tenant switcher + Admin Console)
  3. Property Listing Wizard & Cloudinary Media Management
  4. Tenant Application Pipeline & CNIC/Document Verification
  5. Flexible-Term Kiraya Nama Lease Workspace & Agreement Vault
  6. Smart Lease AI (Statutory Compliance Audit, Clause Inspector, Bilingual Q&A, Rule Brief, PII Redaction)
  7. Rent Ledger, PKR Payment Receipts, Utility Meter Handover & Security Deposit Settlement
  8. Maintenance Ticket Intake & Autonomous AI Repair Triage
  9. Tenancy Chat Hub, Inline Lifecycle Event Cards & Admin Mediation Console
- **Real-World Artifacts:** PKR currency ledgers, 13-digit Pakistani CNIC numbers, IBAN bank transfer receipts, electricity/gas/water meter readings, statutory stamp/police-registration checklists, and bilingual tenancy communication.

## Capabilities and Constraints

- **Stack:** Next.js 15 App Router, React 19, TypeScript, Tailwind CSS v4, shadcn/Base UI primitives, MapLibre GL, TanStack React Query, Zustand, Supabase Auth/Postgres, Cloudinary media uploads.
- **Functional Preservation Constraint:** Visual redesigns preserve 100% of existing pages, sections, copy, workflows, and automated Vitest test suites.
- **Demo Personas:** One-click login personas exist for Landlord, Tenant, and Admin evaluation flows.

## Brand Commitments

- **Name:** Rentillect
- **Voice:** Institutional, civic, clear, and trustworthy—grounded in Pakistani legal terminology (`Kiraya Nama`, `Cantonment Boards`, `CNIC`, `PKR`) without jargon or fluff.

## Evidence on Hand

- Live Next.js frontend in `frontend/src` with 11 Vitest suites (278 unit tests) covering properties, screening, leases, lease AI, payments/maintenance (Phase 6), chat/admin (Phase 7), file uploads, validators, and demo accounts.
- Public landing page, interactive MapLibre property explorer, auth flows, Landlord/Tenant dashboards, Lease Workspace, and Admin Mediation Console.

## Product Principles

1. **Statutory Clarity First:** Legal jurisdiction, compliance status, and binding deadlines are surfaced unmistakably alongside every property and lease.
2. **Domain Separation at a Glance:** Financial verification, legal warnings, AI intelligence, and primary actions must be visually distinct so high-stakes rental records scan effortlessly.
3. **Auditability Over Informality:** Every payment slip, meter reading, repair decision, and chat escalation leaves a structured, timestamped record.
4. **Role-Aware Precision:** Landlords, Tenants, and Admins operate in distinct workspace modes with clear context and zero ambiguity about active authority.

## Accessibility & Inclusion

- WCAG AA contrast compliance across all light and dark surfaces (≥ 4.5:1 for body and metadata copy; ≥ 3:1 for large headings, controls, and icons).
- Clear keyboard focus indicators, `tabular-nums` alignment for financial/CNIC/meter figures, and responsive layouts from mobile (`390px`) to desktop (`1440px+`).
