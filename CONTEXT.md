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
| **Role** | Local authorization level: **Admin**, **Editor**, **Staff**. Never derived from directory groups. | permission, group |
| **Document** | A file-backed piece of published content (title, description, tags, file in object storage). Published Documents feed the AI corpus. | file, attachment, post |
| **AI Corpus** | The set of published Documents (and optionally crawled web pages) indexed into the vector store for retrieval. | index, knowledge base (informal only) |
| **Data Source** | A registered external database the Ask-database assistant may query read-only. | connection, DB (in code) |
| **Scope** | Which corpus an AI question targets: **all** (your documents), **web** (crawled site), **database** (a data source). | mode, channel |

## Your domain terms

<!-- Add rows as you build. Example:

| **Project** | A unit of work a user creates and archives. | task, board |

-->

| Term | Meaning | Avoid |
|---|---|---|
| | | |
