---
name: addon-pii-encryption
description: Application-level encryption at rest for PII columns using Fernet via a SQLAlchemy TypeDecorator, with key rotation support.
---

# Add-on: PII Encryption at Rest

## When to Use
Storing government IDs, health data, bank details, or contract/compliance requirements name field-level encryption. NOT for passwords (already argon2) or general "just in case" — it costs searchability.

## Design
- `cryptography.fernet.MultiFernet` — first key encrypts, all keys decrypt → rotation = prepend new key, re-encrypt lazily/batch.
- SQLAlchemy `TypeDecorator`:

```python
class EncryptedStr(TypeDecorator[str]):
    impl = Text
    cache_ok = True
    def process_bind_param(self, value, dialect):
        return fernet().encrypt(value.encode()).decode() if value is not None else None
    def process_result_value(self, value, dialect):
        return fernet().decrypt(value.encode()).decode() if value is not None else None
```

- Keys via `PII_ENCRYPTION_KEYS` env (comma-separated, newest first) — Render env var / AWS Secrets Manager; NEVER in code or migrations.
- Tradeoffs to document at call sites: encrypted columns can't be `WHERE`d/`LIKE`d/indexed. Need lookup? Store an additional HMAC-based blind index column (`hmac_sha256(key, normalized_value)`, unique-indexable).
- Startup check: `config.py` validates keys parse as Fernet keys when any `EncryptedStr` model is registered.

## Files per layer
- api: `app/db_types.py` (`EncryptedStr`, blind-index helper), `config.py` key field + validation, apply type on target model columns.

## Migration
New columns: plain autogenerate. Existing plaintext columns: two-step — add encrypted column, backfill in a data migration batch loop, drop old column in a later release (zero-downtime rule from `database-migrations` skill).

## Test plan
Round-trip through a real PG row (value in DB ≠ plaintext — assert via raw SQL); MultiFernet decrypts old-key data after rotation; blind index lookup finds the row; missing/garbage key fails startup loudly.
