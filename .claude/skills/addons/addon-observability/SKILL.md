---
name: addon-observability
description: Metrics endpoint (Prometheus) and distributed tracing (OpenTelemetry) on top of the base structlog + request-id + Sentry stack.
---

# Add-on: Observability (Metrics + Tracing)

## When to Use
The product has real traffic and "why is this slow?" questions Sentry alone can't answer, or an ops requirement names Prometheus/Grafana/OTel. The base already ships the first pillar — structured JSON logs with request-id correlation ([app/logging.py](../../../apps/api/app/logging.py), [app/middleware.py](../../../apps/api/app/middleware.py)) — plus Sentry for errors. Add the other two pillars here. Skip while the product has no users; dashboards for zero traffic are decoration.

## Design
- **Metrics**: `prometheus-fastapi-instrumentator` — one-liner instrumentation exposing `/metrics` (request rate/duration/status by handler). Gate the endpoint: internal-only (Render private service scrape, or basic-auth env token) — never public.
- **Celery metrics**: `celery-exporter` sidecar (deploy-level, no code) or task-event hooks if only a few counters matter.
- **Tracing**: `opentelemetry-instrumentation-fastapi` + `-sqlalchemy` + `-redis` + `-celery`, OTLP exporter. Env-driven: `OTEL_EXPORTER_OTLP_ENDPOINT` unset ⇒ tracing off (mirror the Sentry no-op pattern). Backend: Grafana Cloud/Tempo, Honeycomb, or Jaeger locally.
- **Correlation**: inject `trace_id` into structlog contextvars next to `request_id` so logs ↔ traces cross-link; pass `traceparent` header from web/mobile clients only if frontend tracing is genuinely wanted (usually not at first).
- **Dashboards/alerts**: start with 4 golden signals per service (rate, errors, duration p95, saturation). Alert on error-rate and p95 breaches, not on individual metrics.

## Files per layer
- api: `app/observability.py` (instrumentator setup + OTel init, called from lifespan), `config.py` fields (`metrics_enabled`, `otel_exporter_otlp_endpoint`), deps via `uv add prometheus-fastapi-instrumentator opentelemetry-distro opentelemetry-exporter-otlp opentelemetry-instrumentation-{fastapi,sqlalchemy,redis,celery}`.
- `app/logging.py`: processor adding current trace_id when a span is active.
- render.yaml / compose: OTLP endpoint env (`sync: false`); local dev optional `docker compose --profile otel` with Jaeger all-in-one.
- `.env.example`: document both vars, default off.

## Migration
None.

## Test plan
`/metrics` returns Prometheus text format and requires the auth token; requests increment the handler counter; with a test OTLP collector (in-memory span exporter), one HTTP request yields a server span with child DB span; tracing fully disabled (no exporter warnings) when env unset; existing test suite untouched/green.
