# HRMIS on Your Starter — Architecture Mapping

How to build the Dubai HRMIS on top of the FastAPI ↔ React ↔ Expo starter, keeping every convention the repo already enforces (layer discipline, generated contracts, soft deletes, cursor pagination, Celery, MinIO/S3, strict types).

**Verdict first:** the starter is a genuinely strong fit. It already solves the Python/TypeScript split (orval-generated contracts give web and mobile typed hooks from your Pydantic schemas), already has the file-storage pattern your document vault needs, already has Celery for your expiry/notification/payroll jobs, and its `Document` domain is 70% of your employee-document module. **The one big architectural piece it's missing is multi-tenancy** — that's your first job, and it must land before any HRMIS domain code.

---

## 1. ADR-0002: Multi-Tenancy (write this ADR before any feature)

**Decision: shared database, shared schema, `tenant_id` on every row, enforced by PostgreSQL Row-Level Security — not just repository filters.**

Implementation on this stack:

- **`TenantMixin`** alongside the existing `SoftDeleteMixin`: `tenant_id: Mapped[UUID]` FK to `tenants`, indexed. Every HRMIS model uses both mixins.
- **RLS policies** in an Alembic migration per table:
  `CREATE POLICY tenant_isolation ON employees USING (tenant_id = current_setting('app.tenant_id')::uuid);`
  plus `ALTER TABLE ... ENABLE ROW LEVEL SECURITY` and `FORCE ROW LEVEL SECURITY` (so even the app's own role can't bypass it).
- **FastAPI dependency** resolves tenant from the JWT claim (put `tenant_id` in the access token at login), then per request/transaction: `SET LOCAL app.tenant_id = :id` on the session. This lives in one place — a `get_tenant_session` dependency that wraps the existing session dependency. Routers never think about tenancy; it's ambient.
- **Celery tasks always take `tenant_id` as an explicit first argument** and set the same session variable before touching the DB. Never enqueue a task without it. (Beat jobs like the expiry scanner iterate tenants and fan out one sub-task per tenant.)
- **Partial index rule extended:** the repo mandates `(owner_col, created_at, id) WHERE deleted_at IS NULL` — for HRMIS tables the leading column becomes `tenant_id`, i.e. `(tenant_id, created_at, id) WHERE deleted_at IS NULL`, so cursor pagination stays index-only per tenant.
- **Hierarchy inside a tenant:** `Tenant → Company → (Employee, Client → Site → Deployment)`. `company_id` is a normal scoped FK (multi-company = your Repacking Services / Street Cafeteria case); RLS only enforces `tenant_id`, the service layer enforces company scoping via the user's company grants.
- **Tenant resolution for web:** subdomain (`acme.yourapp.ae`) → login → tenant claim in JWT. Mobile: tenant chosen at login (email lookup or company code).
- Alembic check still gates drift; add a CI test that asserts every table with `TenantMixin` has an RLS policy (introspect `pg_policies`) — this prevents the classic "new table, forgot the policy" leak.

**Roles:** keep the repo's "roles are local" rule. Replace Admin/Editor/Staff with the HRMIS set (SuperAdmin, HRManager, OpsManager, Accounts, Supervisor, PRO, Employee, ClientPortal) as a `role` + `permission` model per tenant. Field-level redaction (Supervisor never sees salary) happens in the schema layer: separate Pydantic response models per permission tier (`EmployeeOut` vs `EmployeeOutWithComp`), selected in the service — never filtered in the frontend.

---

## 2. Domain Map — what copies which reference shape

The repo has two living style guides: `auth` (plain CRUD shape) and `Document` (content + object storage shape). Map every HRMIS domain to one of them:

| Domain (build order) | Copies shape of | Notes |
|---|---|---|
| `tenants`, `companies` | auth | Plus per-tenant feature flags (JSONB) — sell modules à la carte |
| `employees` | auth | Custom fields via `custom_field_definitions` + JSONB values column; duplicate detection service (Emirates ID / passport no.) |
| `employee_documents` | **Document** | This is the starter's Document domain, extended — see §3 |
| `notification_rules`, `notifications` | auth | Plus Celery beat scanner — see §4 |
| `attendance` (punches, days, shifts, rosters) | auth | Mobile-first — see §6 |
| `leave` (types, requests, balances) | auth | Balance mutations only inside service-layer transactions |
| `payroll` (structures, runs, items, loans, gratuity, WPS batches) | auth | Money rules — see §5 |
| `clients`, `sites`, `deployments`, `invoices` | auth | Timesheet→invoice service composes attendance + rate cards |
| `letters`, `letter_templates` | Document | Generated PDFs stored in MinIO/S3, QR verify endpoint is public (no auth, token-based) |
| `audit_logs` | — | SQLAlchemy event listener / service decorator, append-only, no soft delete |

Each domain follows `docs/adding-a-domain.md` end to end: model → migration → repository → service → router → schema → `task contracts` → web feature → mobile feature → tests. Don't batch domains — one vertical slice at a time keeps `task check` green and contracts honest.

---

## 3. Employee Documents = the Document domain, extended

Extend rather than fork:

- Add to the model: `employee_id`, `document_type_id` (typed: passport, visa, EID, labour card, insurance…), `document_number`, `issue_date`, **`expiry_date` (indexed)**, `version`, `supersedes_id` (renewal chains — a renewed visa points at the old one, which archives and stops alerting).
- Files stay in MinIO/S3 via presigned URLs per the repo rule — never through the API. Watermarked download = a Celery task that renders the watermark copy to a temp object and returns a short-lived presigned URL.
- **OCR pipeline:** upload → Celery task → MRZ parse (passports; `fastmrz`/`mrz` libs) or Textract/Document AI (EID, labour cards) → returns extracted fields as a *suggestion payload* the UI shows for human confirmation → confirmed values write to the employee record. Never auto-write OCR output to master data.
- Document checklists per nationality/designation = a `document_requirements` table; the profile computes missing/expiring against it.

**AI module tie-in:** because employee documents ride the Document domain, they can feed the existing RAG corpus — but exclude them by default (PII). Instead, point RAG at HR policies, contracts templates, and announcements ("what's the sick leave policy?" in the employee app). Keep `AI_ENABLED=false` as the default tier; it's an upsell.

---

## 4. Expiry Engine & Notifications (Celery)

- **Celery beat**, daily 06:00 Asia/Dubai: `scan_expiries` → one sub-task per tenant → evaluates `notification_rules` ladders (90/60/30/15/7/1/expired, configurable per document type per tenant).
- **Idempotency is the whole game:** a `notification_dispatches` table with a unique key `(tenant_id, document_id, rule_step, channel)` — insert-or-skip before sending. The scanner can run twice safely; nobody gets double WhatsApp'd.
- Channel adapters behind one interface: email (SES/Resend), SMS (Unifonic/Twilio), WhatsApp (Meta Business API), in-app (a `notifications` table the dashboard and mobile poll/subscribe). Config in `app/config.py` + `.env.example` per repo rule.
- Escalation = another rule step targeting the manager chain; renewal-in-progress status suppresses the ladder.

---

## 5. Payroll & WPS — the "money code" rules

This is where the repo's discipline pays off; add three more rules on top:

- **All money as `Decimal` in fils (minor units)** — model columns `Numeric(12, 0)`, Pydantic `Decimal`, zero floats anywhere. Contracts will surface these as strings to TS; that's correct.
- **`payroll_run` is a state machine:** `draft → calculated → approved → locked → wps_exported → paid`. Transitions only in the service layer, each writing `audit_logs`. Maker-checker: the approver must differ from the calculator.
- **The WPS SIF generator is a pure function** (`payroll domain → bytes`) with **golden-file tests** — real anonymized SIF fixtures checked against byte-for-byte output. Same pattern for gratuity/EOSB and OT calculators: pure, exhaustively unit-tested, near-100% coverage (the repo's 80% gate is not enough here — enforce per-module coverage in CI for `app/payroll/**`).
- Extend the repo's CODEOWNERS/reviewer idea: `security-reviewer` before merging auth changes; add a required senior review + `database-reviewer` pass on anything under `payroll/` and the RLS migrations.
- Payslip PDFs: WeasyPrint in a Celery task → MinIO/S3 → presigned URL, Arabic+English template (WeasyPrint handles RTL well with proper fonts).

---

## 6. Attendance & the Expo App

The mobile app is the employee-facing product: punch in/out, payslips, leave, documents, announcements.

- **Punch flow:** device captures GPS + optional selfie → posts to `POST /attendance/punches`. **Server validates the geofence** (site polygon/radius from the `sites` table) — never trust client-side validation. Selfie to MinIO via presigned upload.
- **Offline-first punches:** labour camps have bad signal. Queue punches locally (expo-sqlite), each with a client-generated UUID; sync when online; the endpoint upserts on that UUID (idempotent). This is an addon-worthy pattern — check `.claude/skills/addons/` for the offline addon before building it fresh.
- Supervisor bulk marking is a web feature (grid UI) hitting a bulk endpoint that fans out through the same service as single punches.
- Biometric devices (ZKTeco etc.) push to a dedicated ingest endpoint with device API keys — treat it as another punch source, same service path.
- Shift/roster engine computes `attendance_days` (late, OT at 125%/150%, absent, Ramadan hours) as a nightly Celery task per tenant — derived data, recomputable, never hand-edited.

---

## 7. Reuse the AI Module Deliberately

Two of your blueprint features are already built in this starter:

1. **Custom report builder ≈ the text-to-SQL module.** Register the (RLS-scoped!) Postgres source, and "client-wise staff count by month, export to Excel" becomes a prompt with CSV/XLSX/PDF export already wired. Guardrails: the text-to-SQL connection must use a DB role that is subject to RLS with the tenant setting applied — never a superuser connection. This alone is an "international-grade" demo feature competitors charge enterprise prices for.
2. **RAG over HR policies** → employee self-service Q&A in the app ("how many sick days do I have left?" — combine RAG for policy + a tool call for their balance).

Keep both behind the existing `AI_ENABLED` flag per tenant = a clean premium tier.

---

## 8. Infra & Delivery

- Dev/staging on **Render** (the starter's default — fastest path), production on the **AWS Terraform reference activated in `me-central-1`** for UAE data residency: RDS Postgres, ElastiCache, S3 (replacing MinIO in prod — same S3 API, config-only switch), ECS for api + worker + beat.
- Qdrant: managed Qdrant Cloud or a small ECS service, only for AI-tier tenants.
- CI stays the starter's `task check` + security job; add: RLS-policy presence test (§1), payroll golden-file suite, per-module coverage gate on `payroll/**`, and a nightly Playwright run against staging seeded with demo tenant data.
- `docs/adr/`: write ADR-0002 tenancy (§1), ADR-0003 money handling, ADR-0004 WPS golden files, ADR-0005 offline punch sync — before their implementations. Use the `grill-with-docs` skill to stress-test the tenancy ADR first; it's the decision everything else sits on.

---

## 9. Build Order (mapped to the repo workflow)

1. **Tenancy layer** — TenantMixin, RLS migrations + CI policy test, tenant-aware session dependency, roles/permissions rework, seed script for a demo tenant. *Nothing else starts until `task check` is green here.*
2. **Companies + Employees** (auth shape) + Excel import (pandas/openpyxl in a Celery task, validation-preview → commit two-step).
3. **Employee Documents** (extend Document) + expiry engine + notifications (email + in-app first, WhatsApp next). ← *sellable MVP; demo with pilot customers' real spreadsheets*
4. **Attendance** (mobile punch + offline sync + supervisor grid) → **Leave**.
5. **Payroll → WPS SIF → gratuity → payslips** (golden-file tested).
6. **Clients/Deployments → timesheet→invoice → client portal role.**
7. **Letters + e-sign/QR, accommodation, announcements; AI tier on top.**

Each step = one domain slice through `docs/adding-a-domain.md`, one PR series, contracts regenerated, tests shipped with the feature.
