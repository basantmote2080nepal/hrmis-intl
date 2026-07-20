# Handoff: Meridian HR — HRMIS Prototype

## Overview
Clickable prototype for "Meridian HR", an HRMIS SaaS for UAE clients (Dubai mainland/MOHRE, free zones, DIFC/ADGM). Demonstrates the core product idea: switching the active Legal Entity reshapes the dashboard and other screens based on jurisdiction (mainland vs. DIFC) and, for employees, nationality.

## About the Design Files
The bundled file (`Meridian HR.dc.html`) is a **design reference built in HTML** — a working prototype showing intended look, content, and interaction, not production code to copy directly. The task is to **recreate this design in your app's real stack** (Next.js/React per the product spec, or whatever your codebase already uses) using your existing component library, routing, and data layer — not to ship this HTML file as-is.

## Fidelity
**High-fidelity.** Colors, type scale, spacing, radii, and copy are final-ish; treat pixel values and colors below as the source of truth. Layout/interaction logic (what changes per jurisdiction) is the most important thing to preserve exactly.

## Screens / Views

### 1. HR admin dashboard (mainland entity selected)
- **Purpose**: At-a-glance view of headcount, payroll status, compliance risk, and end-of-service liability for the active legal entity.
- **Layout**: Sticky top bar (64px) + content area, max-width 1400px, centered, 32px/40px padding.
  - Top bar: logo mark (28px rounded square, accent bg, "M") + "Meridian HR" wordmark, then a legal-entity switcher button (pill, hairline border, shows `{entity name} · {jurisdiction label}`, opens a dropdown listing all entities), then horizontal nav (Dashboard / Core HR / Time & leave / Payroll / Compliance — active item gets tinted background + accent text). Right side: EN | عربي toggle button, light/dark toggle button, a notification icon (32px square, hairline border, red count badge top-right), and a 30px circular avatar.
  - Metric row: 4 equal cards in a grid, 16px gap. Each card: 13px muted label, then a 24px/500 value. Card 2 (pay run) also shows a tinted pill badge next to the amount. Card 3 (docs expiring) renders its value in the danger color. Card 4 has a 5px progress bar under the value.
  - Below: 2-column grid (1.4fr / 1fr, 16px gap): "Expiring documents" list (type badge pill + employee name + days-remaining pill, severity-colored, one row per employee/document, divided by hairline borders) and "End-of-service liability" panel (stacked label/value rows).
- **Components/content** (mainland — Acme Trading LLC · Mainland (MOHRE)):
  - Active employees: 128
  - Current pay run: AED 842,500 · badge "SIF ready" (amber tint)
  - Documents expiring in 60 days: 14 (red)
  - Emiratisation: 6.2% value, "target: 10%" sub-label, progress bar at 62%
  - Expiring documents: badge one of Employment visa / Emirates ID / Labour card / Residence visa (color-coded blue/amber/green), employee name, days pill (red ≤14 days, amber ≤30, neutral otherwise)
  - End-of-service liability rows: EOSB accrual (ledger) — AED 486,200; GPSSA contributions (UAE nationals) — AED 18,400; ILOE enrolment — 96% enrolled; Leave encashment reserve — AED 52,300

### 2. Same dashboard, DIFC entity selected
- Identical layout and components to screen 1; only the data/labels change because jurisdiction drives the rules:
  - Active employees: 46
  - Current pay run: AED 512,300 · badge "Bank transfer" (blue tint, no WPS/SIF concept)
  - Documents expiring in 60 days: 5
  - 4th card becomes "DEWS funding": 98.2% value, "Contributions current" sub, 98% bar
  - End-of-service panel becomes DEWS contributions: 5.83% tier (0–5 yrs) — AED 28,100; 8.33% tier (5+ yrs) — AED 19,600; Funding ratio — 98.2% funded; Leave encashment reserve — AED 21,800
- **This reshape-on-switch behavior is the core product idea** — the two screens must share one component/template driven entirely by an "applicable policies for this jurisdiction" data source, never hardcoded per-screen branches.

### 3. Pay-run wizard
- **Purpose**: Run payroll for the active entity through Draft → Review payslips → Generate SIF/bank file → Bank confirmation.
- **Layout**: Header (`Pay run · {entity name}`), then a horizontal stepper (4 circular numbered nodes connected by hairline lines; done/active nodes get accent-filled circle + white number, upcoming nodes get muted/neutral circle). Steps are clickable to jump back to any completed step. Content panel below changes per step:
  - **Draft**: 3-up stat row (Pay period, Employees, Gross total) + "Start review" button.
  - **Review payslips**: table with columns Employee / Basic salary / Allowances / Gross, one row per employee, hairline row dividers; Back + Continue buttons bottom-right.
  - **Generate SIF** (label is "Generate SIF (WPS file)" for mainland, "Generate bank transfer file" for DIFC): centered panel, gross total + employee count, one prominent large button that triggers a brief "Generating…" state (~900ms) then auto-advances to the confirmation step.
  - **Bank confirmation**: green dot + "{action label} confirmed", summary line, "Mark pay run complete" button (returns to dashboard).

### 4. Employee profile
- **Purpose**: One employee's employment details, documents, and jurisdiction-driven benefit.
- **Layout**: Back-to-directory button, header (64px circular initials avatar, name, role · entity/jurisdiction). 2-column grid: "Employment" card (Department, Manager, Contract type, Joined, Nationality as label/value rows) and a benefits card whose **title and rows change by rule**: nationality `UAE` → "GPSSA pension" (employee 5% / employer 12.5% contributions, enrolment status); else jurisdiction `DIFC` → "DEWS savings plan" (5.83%/8.33% tier by tenure, monthly contribution, vested balance); else → "EOSB accrual" (accrued to date, 21-day rate rule, projected value at 5 years). Below: "Documents" grid of cards, each with a type badge, expiry date, and a days-remaining severity pill.
- There's also a simple **employee directory** screen (list of employees for the active entity, avatar+name+role+department+nationality rows) that the profile is reached from — Core HR nav item.

## Interactions & Behavior
- **Legal entity switcher** (top bar): opens a dropdown of all legal entities; selecting one updates `entityId` state, closes the dropdown, resets to the dashboard screen and wizard step 0. Every dashboard value, badge, and panel is derived from the selected entity's `jurisdiction` — no per-screen hardcoding.
- **Top nav**: Dashboard / Time & leave / Compliance → dashboard screen. Core HR → employee directory. Payroll → pay-run wizard (reset to step 0 on entry).
- **Language toggle** ("EN | عربي"): flips `lang` state; chrome copy (nav labels, section headers, buttons) swaps to Arabic strings and the whole app's `dir` attribute flips to `rtl` (this also visually reverses flex row ordering). Numbers/currency/employee data are not translated in this pass.
- **Theme toggle**: flips `theme` between light/dark; every surface/border/text color is read from a small token object, not hardcoded per element.
- **Wizard stepper**: clicking a completed or current step jumps to it; clicking an upcoming step is disabled. "Generate SIF" button sets a busy flag, shows "Generating…", then after ~900ms clears the flag and advances to the confirmation step.
- **Directory row click** → opens that employee's profile. "Back to directory" returns.

## State Management
- `screen`: `'dashboard' | 'directory' | 'profile' | 'payrun'`
- `entityId`: id of the selected legal entity (drives all jurisdiction-conditional data)
- `theme`: `'light' | 'dark'`
- `lang`: `'en' | 'ar'`
- `wizardStep`: `0–3`
- `entityMenuOpen`: boolean
- `selectedEmployeeId`: id or null
- `sifBusy`: boolean (SIF/bank-file "generating" transient state)
- All jurisdiction-dependent copy/values (badge label, 4th metric card, end-of-service panel rows, benefit card type, wizard step-3 label) should be computed from a single "applicable policies for this jurisdiction" resolver — mirrors the real product's Jurisdiction Rule Engine (strategy pattern keyed by jurisdiction + nationality) described in the original product spec, so implementers should fetch/derive this from an API rather than branch per-component.

## Design Tokens

**Colors** (as CSS `oklch()`; convert to hex/HSL if your system requires):
- Light: bg `oklch(0.98 0.003 250)`, surface `oklch(1 0 0)`, surfaceAlt `oklch(0.96 0.004 250)`, border `oklch(0.91 0.005 250)`, text `oklch(0.22 0.01 250)`, textMuted `oklch(0.5 0.01 250)`
- Dark: bg `oklch(0.19 0.01 250)`, surface `oklch(0.24 0.012 250)`, surfaceAlt `oklch(0.28 0.012 250)`, border `oklch(0.34 0.012 250)`, text `oklch(0.95 0.005 250)`, textMuted `oklch(0.68 0.01 250)`
- Accent (brand/primary): `oklch(0.55 0.14 250)`, soft tint `oklch(0.94 0.03 250)` (light) / `oklch(0.32 0.06 250)` (dark)
- Danger: `oklch(0.5 0.18 25)`, soft `oklch(0.94 0.06 25)` / `oklch(0.32 0.08 25)`
- Amber: `oklch(0.55 0.15 75)`, soft `oklch(0.94 0.07 75)` / `oklch(0.34 0.07 75)`
- Green: `oklch(0.5 0.13 150)`, soft `oklch(0.94 0.06 150)` / `oklch(0.32 0.06 150)`
- Badges: tinted "soft" background + full-strength same-hue text color (never a different hue for bg vs text)

**Typography**: Inter (400/500/600/700). Metric card label 13px/muted, value 24px/weight 500. Section headers 14px/600. Body 13px. Page title 22px/600.

**Radii**: cards/panels 12px, pills/buttons ~7–9px, badges 6px (rectangular) or 99px (pill), avatars circular.

**Borders**: 1px hairline using the `border` token throughout (cards, table rows, top bar).

**Spacing**: page padding 32px top/bottom, 40px sides; card padding ~18–20px; grid/flex gaps 16px (cards), 12–14px (list rows).

## Assets
No external images — avatars use initials on a tinted accent circle. No icon set is used (notification indicator is a plain dot + numeric badge, not an icon font/SVG) — if your design system has a bell icon, swap it in.

## Files
- `Meridian HR.dc.html` — the full prototype (all 4 screens/states in one file, state-driven). This is a Design Component format specific to this prototyping tool (inline-styled template + a small JS logic class); read it as a spec, not as code to import into your app.
