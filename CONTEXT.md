# CONTEXT.md — Domain Glossary

The source of truth for **names** in this project. Agents and humans use these
exact terms in code, schemas, UI, and docs. Fill it in as your product takes
shape; keep it short and authoritative. (The `grill-with-docs` skill maintains
this file alongside `docs/adr/`.)

## How to use this file

- One entry per domain concept. Define the term, then list its _Avoid_ synonyms
  so nobody reintroduces drift.
- When you add a domain, add its nouns here **before** writing the model.
- If two terms mean the same thing, pick one and retire the other here.

## Core terms (shipped)

| Term | Meaning | Avoid |
|---|---|---|
| **User** | A local account. Identity may come from an external directory (LDAP/SSO); roles are always local. | member, account (when you mean User) |
| **Role** | Local authorization level per tenant: **SuperAdmin, HRManager, OpsManager, Accounts, Supervisor, PRO, Employee, ClientPortal**. Never derived from directory groups. | permission, group |
| **Document** | A file-backed piece of published content (title, description, tags, file in object storage). Published Documents feed the AI corpus. | file, attachment, post |
| **AI Corpus** | The set of published Documents indexed into the vector store for retrieval. | index, knowledge base (informal only) |
| **Data Source** | A registered external database the Ask-database assistant may query read-only. | connection, DB (in code) |
| **Scope** | Which corpus an AI question targets: **all** (your documents), **database** (a data source). | mode, channel |

## HRMIS domain terms

| Term | Meaning | Avoid |
|---|---|---|
| **Tenant** | A customer organisation; the Row-Level-Security isolation boundary. Every HRMIS row carries a `tenant_id`. See ADR-0002. | customer, org (in code), account |
| **Company** | A grouping of legal entities inside one Tenant (e.g. a holding group). | organization, business |
| **Legal Entity** | A registered employer under a Company, bound to one **Jurisdiction**. The active Legal Entity drives every jurisdiction-conditional screen. | branch, office, entity (alone) |
| **Jurisdiction** | The regulatory regime a Legal Entity operates under: **mainland_mohre**, **difc**, **adgm**, **freezone**. Drives pay channel, end-of-service scheme, and metrics. | region, zone, location |
| **Emiratisation** | Mandated share of UAE-national employees (mainland metric, target-tracked). | localisation, nationalisation |
| **EOSB** | End-of-Service Benefits — statutory gratuity accrual (21-day/yr first 5 yrs, 30-day after) for mainland/free-zone entities. | gratuity (in code), severance |
| **DEWS** | DIFC Employee Workplace Savings — funded end-of-service scheme replacing EOSB in DIFC/ADGM. | savings plan (alone) |
| **GPSSA** | UAE pension authority; contributions for UAE-national employees (employee 5% / employer 12.5%). | pension (alone) |
| **ILOE** | Involuntary Loss of Employment insurance (mandatory enrolment). | unemployment insurance |
| **WPS / SIF** | Wage Protection System; the Salary Information File uploaded to it (mainland pay channel). | bank file (for mainland), payroll export |
| **PRO** | Public Relations Officer — the role handling government document processing (visas, labour cards). | liaison, government officer |

## Your domain terms

<!-- Add rows as you build. Example:

| **Project** | A unit of work a user creates and archives. | task, board |

-->

| Term | Meaning | Avoid |
|---|---|---|
| | | |
