---
name: Rentillect
description: Civic Navy & Multani Cobalt design system for Pakistani residential rental lifecycle and legal compliance.
colors:
  canvas-travertine: "#f6f5f0"
  surface-pure: "#ffffff"
  surface-subtle: "#efede6"
  ink-primary: "#0f172a"
  ink-secondary: "#475569"
  border-stone: "#dfdcd2"
  divider-hairline: "#ebe8e0"
  border-input: "#cbc7bb"
  civic-navy: "#13213c"
  civic-navy-muted: "#1c3054"
  civic-navy-border: "#1f3358"
  multani-cobalt: "#1d4ed8"
  multani-cobalt-hover: "#1e40af"
  multani-cobalt-soft: "#eff6ff"
  burnished-brass: "#b4690e"
  burnished-brass-soft: "#fef7e6"
  burnished-brass-ink: "#854d0e"
  verified-jade: "#0f766e"
  verified-jade-soft: "#ecfaf7"
  verified-jade-ink: "#115e59"
  royal-indigo: "#4f46e5"
  royal-indigo-soft: "#eef2ff"
  royal-indigo-ink: "#3730a3"
  crimson-risk: "#be123c"
  crimson-risk-soft: "#fff1f2"
  crimson-risk-ink: "#9f1239"
typography:
  display:
    fontFamily: "Sora, system-ui, sans-serif"
    fontSize: "3rem"
    fontWeight: 600
    lineHeight: 1.08
    letterSpacing: "-0.02em"
  headline:
    fontFamily: "Sora, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 600
    lineHeight: 1.25
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Sora, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 600
    lineHeight: 1.4
    letterSpacing: "-0.015em"
  body:
    fontFamily: "Public Sans, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: "Public Sans, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 500
    lineHeight: 1.4
  mono:
    fontFamily: "JetBrains Mono, ui-monospace, monospace"
    fontSize: "0.75rem"
    fontWeight: 500
    lineHeight: 1.4
rounded:
  sm: "6px"
  md: "8px"
  lg: "10px"
  xl: "14px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "24px"
  xl: "40px"
components:
  button-primary:
    backgroundColor: "{colors.multani-cobalt}"
    textColor: "{colors.surface-pure}"
    rounded: "{rounded.md}"
    padding: "10px 18px"
  button-primary-hover:
    backgroundColor: "{colors.multani-cobalt-hover}"
  button-outline:
    backgroundColor: "{colors.surface-pure}"
    textColor: "{colors.ink-primary}"
    rounded: "{rounded.md}"
    padding: "10px 16px"
  card-ledger:
    backgroundColor: "{colors.surface-pure}"
    textColor: "{colors.ink-primary}"
    rounded: "{rounded.xl}"
    padding: "20px"
  sidebar-rail:
    backgroundColor: "{colors.civic-navy}"
    textColor: "{colors.surface-pure}"
    width: "256px"
  seal-cantonment:
    backgroundColor: "{colors.burnished-brass-soft}"
    textColor: "{colors.burnished-brass-ink}"
    rounded: "{rounded.sm}"
    padding: "2px 8px"
  badge-verified:
    backgroundColor: "{colors.verified-jade-soft}"
    textColor: "{colors.verified-jade-ink}"
    rounded: "{rounded.sm}"
    padding: "2px 8px"
  badge-ai:
    backgroundColor: "{colors.royal-indigo-soft}"
    textColor: "{colors.royal-indigo-ink}"
    rounded: "{rounded.sm}"
    padding: "2px 8px"
---

# Design System: Rentillect

## Overview

**Creative North Star: "The Civic Gazette & Kashi Ledger"**

Rentillect's interface draws from two enduring Pakistani visual traditions: the glazed Multani and Hala kashi tilework that pairs deep indigo-cobalt against sunlit travertine limestone, and the crisp typographic hierarchy of civic court gazettes and property deeds. The result is an institutional, high-trust workspace where landlords, tenants, and mediation administrators can scan high-stakes legal and financial records without visual fatigue.

Rather than collapsing every signal into a single hue, the system separates structural authority (**Deep Civic Navy**), interactive agency (**Multani Cobalt**), statutory jurisdiction & pending obligations (**Burnished Brass**), verified compliance & settled finances (**Verified Jade**), AI intelligence (**Royal Indigo**), and legal/financial risk (**Crimson**). Warm Travertine ground surfaces and Pure White elevated containers establish clean figure-ground separation across dense tables, maps, and lease dossiers.

**Key Characteristics:**
- Sunlit Warm Travertine canvas paired with elevated Pure White architectural cards.
- Deep Civic Navy structural anchors for the sidebar rail, authentication folio, hero ledger header, and outgoing chat messages.
- Role-coded workspace chrome inside the sidebar: Multani Cobalt for Landlord, Verified Jade for Tenant, and Burnished Brass for Admin Mediation.
- Domain-coded semantic accents so financial receipts, Cantonment Board seals, AI clause audits, and overdue alerts read distinctly at a glance.
- Crisp tabular numeral alignment for PKR amounts, 13-digit CNICs, IBANs, and utility meter logs.

## Colors

A multi-hue institutional palette calibrated for WCAG AA contrast across both sunlit travertine light surfaces and deep civic navy anchors.

### Primary
- **Multani Cobalt** (`colors.multani-cobalt`): Primary interactive buttons, text links, active navigation indicators, Landlord workspace accent, and MapLibre property clusters (6.7:1 contrast with white text).
- **Multani Cobalt Hover** (`colors.multani-cobalt-hover`): Pressed and hover state for primary interactive actions.
- **Multani Cobalt Soft** (`colors.multani-cobalt-soft`): Active public nav pills, Provincial/ICT statutory jurisdiction seals, and Landlord role-selection wells.

### Secondary
- **Deep Civic Navy** (`colors.civic-navy`): Structural dark anchors including the fixed sidebar rail, authentication ledger panel, landing hero ledger header, and outgoing chat bubbles.
- **Burnished Brass** (`colors.burnished-brass` / `colors.burnished-brass-soft` / `colors.burnished-brass-ink`): Cantonment Board statutory seals, legal deadlines, pending payment/approval badges, active MapLibre pin & floating price pill, and Admin Mediation console accent.
- **Verified Jade** (`colors.verified-jade` / `colors.verified-jade-soft` / `colors.verified-jade-ink`): Strictly reserved for verified CNICs, active/compliant leases, paid rent receipts, compliance progress bars, system online status, and Tenant workspace accent.

### Tertiary
- **Royal Indigo** (`colors.royal-indigo` / `colors.royal-indigo-soft` / `colors.royal-indigo-ink`): Signature accent for the Smart Lease AI workbench tab, bilingual English/Roman Urdu Q&A starter chips, PII redaction stamps, and autonomous maintenance AI triage reasoning blocks.
- **Crimson Risk** (`colors.crimson-risk` / `colors.crimson-risk-soft` / `colors.crimson-risk-ink`): Statutory law conflicts, overdue rent, emergency repair tickets, rejected applications, and destructive actions.

### Neutral
- **Warm Travertine** (`colors.canvas-travertine`): Page background canvas providing quiet warmth behind white cards.
- **Pure Surface** (`colors.surface-pure`): Primary card, modal, and form containers.
- **Subtle Surface** (`colors.surface-subtle`): Ledger strips, table headers, quiet metadata wells, and secondary button fills.
- **Primary Ink** (`colors.ink-primary`): Headings, PKR rent figures, and primary copy (16.5:1 on white).
- **Secondary Ink** (`colors.ink-secondary`): Captions, metadata, and supporting descriptions (7.0:1 on white).
- **Stone Border** (`colors.border-stone`) & **Hairline Divider** (`colors.divider-hairline`): Structural boundaries and internal ledger rules.
- **Input Border** (`colors.border-input`): Form inputs, selects, and outline buttons.

### Named Rules
**The Domain Separation Rule.** Never use Multani Cobalt for "Verified" or "Paid" status badges, and never use Verified Jade for generic primary CTAs. Each semantic hue owns one domain so high-stakes rental statuses remain scannable without reading every label.

**The Role-Coded Chrome Rule.** Inside the Deep Civic Navy sidebar and onboarding role selectors, Landlord state always carries Multani Cobalt, Tenant state always carries Verified Jade, and Admin Mediation always carries Burnished Brass.

## Typography

**Display Font:** Sora (fallback: `system-ui, sans-serif`)
**Body Font:** Public Sans (fallback: `system-ui, sans-serif`)
**Mono Font:** JetBrains Mono (fallback: `ui-monospace, monospace`)

**Character:** Sora brings geometric civic authority to headlines and ledger titles, Public Sans delivers effortless legibility across dense Pakistani rental forms and tables, and JetBrains Mono isolates structured identifiers—CNICs, IBANs, clause numbers, case IDs, and PII redaction tokens—from prose.

### Hierarchy
- **Display** (600, `3rem` / `48px` on desktop, line-height `1.08`, tracking `-0.02em`): Landing hero headline.
- **Headline** (600, `1.5rem` / `24px`, line-height `1.25`, tracking `-0.02em`): Page titles, auth headings, section headers.
- **Title** (600, `1rem` / `16px`, line-height `1.4`): Card titles, ledger headers, property titles.
- **Body** (400, `0.875rem` / `14px`, line-height `1.6`, measure `65–75ch`): Descriptions, legal guidance, chat messages.
- **Label** (500, `0.75rem` / `12px`, line-height `1.4`): Form labels, badges, jurisdiction seals, table headers.
- **Mono** (500, `0.75rem` / `12px`, tabular-nums): CNICs, IBANs, clause indices (`Clause 7`), case IDs (`CASE-XXXX`), PII redaction stamps, and map coordinates.

### Named Rules
**The Tabular Ledger Rule.** Every PKR rent amount, security deposit figure, compliance counter, meter reading, and timestamp must use `tabular-nums` so columns align cleanly across financial ledgers.

## Layout

- **Authenticated Workspace:** Fixed `256px` Deep Civic Navy left sidebar rail on `lg` (`1024px+`) viewports with a slide-over drawer and sticky elevated mobile header below `1024px`. Main workspace content centers inside a `max-w-5xl` (`1024px`) container with `20px–40px` horizontal padding.
- **Public & Discovery Surfaces:** Sticky translucent `max-w-[1440px]` top header bar; landing content framed at `max-w-6xl` (`1152px`); split-view property discovery pairs scrollable listing cards with a full-height MapLibre GL WebGL atlas.
- **Hairline Ledger Grids:** Related metrics and financial summaries use `1px` stone-border hairline grids (`gap-px` over `border-border`) inside rounded `10px–14px` containers.

## Elevation & Depth

Rentillect uses a **subtle architectural lift** hybrid: hairline stone borders define structure at rest, paired with soft offset shadows (`shadow-xs` / `shadow-sm`) on primary cards and interactive hover states to separate elevated white surfaces from the Warm Travertine ground.

### Shadow Vocabulary
- **Card Rest** (`box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05), 0 1px 3px rgba(15, 23, 42, 0.04)`): Default elevation for cards, forms, and KPI grids.
- **Card Hover** (`box-shadow: 0 8px 20px -6px rgba(15, 23, 42, 0.12), 0 2px 6px -2px rgba(15, 23, 42, 0.06)`): Interactive discovery cards and map preview popovers.

## Shapes

- **Corners:** Gently rounded architectural radii—`6px` (`sm`) for compact badges and seals, `8px` (`md`) for buttons, inputs, and sidebar items, `10px–14px` (`lg`/`xl`) for cards, modals, and ledger panels, and `9999px` (`full`) for status dots and MapLibre floating price pills.
- **Borders:** `1px` crisp Stone Borders (`#DFDCD2`) on cards and `1px` Hairline Dividers (`#EBE8E0`) between internal rows.

## Components

### Buttons
- **Shape:** Gently rounded (`8px` radius).
- **Primary:** Multani Cobalt background, pure white text, subtle rest shadow, darkens to Cobalt Hover on hover with `150ms` cubic-bezier transition.
- **Outline / Secondary:** Pure White card surface with Stone/Input border, shifts to Subtle Surface on hover.
- **Destructive:** Crimson Soft fill with Crimson Ink text and subtle Crimson border.

### Cards / Containers
- **Corner Style:** `10px–14px` radius (`rounded-lg` / `rounded-xl`).
- **Background:** Pure White (`#FFFFFF`) over Warm Travertine (`#F6F5F0`).
- **Shadow Strategy:** `shadow-xs` at rest, `shadow-sm` on interactive hover or active selection (Cobalt ring on selected discovery cards).

### Inputs / Fields
- **Style:** `1px` Input Border (`#CBC7BB`), Pure White background, `8px` radius, Cobalt caret color.
- **Focus:** Multani Cobalt border shift with soft `2px` Cobalt focus ring (`ring-primary/15`).

### Navigation
- **Sidebar Rail:** Fixed `256px` Deep Civic Navy rail with role-coded active white pill (Cobalt/Jade/Brass icon + status dot) and inset Deep Navy dual-role switcher.
- **Public Header:** Sticky translucent Pure White bar (`bg-card/95 backdrop-blur-sm`) with Civic Navy brand monogram, Cobalt dot accent, and Cobalt primary CTA.

### Jurisdiction Seal (Signature Component)
- Auto-tagged statutory badge rendering **Burnished Brass** for Cantonment Boards (`Cantonments Rent Restriction Act, 1963`) and **Slate-Cobalt** for Provincial/ICT rent statutes, visually separating legal regimes from Verified Jade badges.

## Do's and Don'ts

### Do:
- **Do** use semantic CSS variables (`bg-background`, `bg-card`, `text-foreground`, `text-muted-foreground`, `bg-primary`, `var(--jade)`, `var(--brass)`, `var(--ai)`) instead of hardcoded hex codes in component JSX.
- **Do** reserve Royal Indigo (`var(--ai)`) strictly for Smart Lease AI, bilingual Q&A, PII redaction stamps, and autonomous maintenance AI triage.
- **Do** apply `font-mono` and `tabular-nums` to CNIC numbers, IBANs, clause numbers, and case IDs.

### Don't:
- **Don't** reintroduce legacy forest-green hexes (`#0F3D2E`, `#13201B`, `#4C5E56`, `#F7F8F6`, `#EDF4F0`).
- **Don't** use raw gray text on Deep Civic Navy surfaces; always use tinted slate-blue (`#CBD5E1` / `#94A8C9`) for WCAG AA legibility.
- **Don't** use Verified Jade for primary action buttons or statutory jurisdiction seals.
