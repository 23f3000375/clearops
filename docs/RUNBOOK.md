# ClearOps Production Operations Runbook (v7.0)

> **Owner:** Forward Deployed Engineering & Platform Reliability Team  
> **Service:** `clearops-unified-enterprise-ai` (`FastAPI` + Static SPA + `SQLAlchemy 2.0`)

## 1. Environment Variable Reference

| Variable | Default | Required in Prod | Description |
| :--- | :--- | :--- | :--- |
| `ENVIRONMENT` | `production` | Yes | Runtime tag (`development`, `test`, `ci`, `production`). |
| `DATABASE_URL` | `sqlite:///./clearops_unified.db` | Yes | SQLite file path for free-tier single-node or `postgresql://user:pass@host:5432/db` (Neon/Supabase) for horizontal scaling. |
| `JWT_SECRET` | Dev fallback | **Yes (Rotate!)** | 64-char random HS256 signing secret (`openssl rand -hex 32`). |
| `DEMO_MODE` | `true` | Yes | `true` enables deterministic zero-cost AI execution; `false` activates live `GEMINI_API_KEY` calls. |
| `GEMINI_API_KEY` | `""` | Optional | Google Gemini API key (`gemini-2.5-flash`) for live multimodal extraction. |
| `ALLOWED_ORIGINS` | `*` | Recommended | Comma-separated allowed CORS origins when hosting frontend separately (e.g., Vercel). |
| `RATE_LIMIT_RPM` | `60` | Yes | Per-IP sliding-window requests-per-minute quota on `/api/v1/*`. |
| `AUTO_APPROVE_CEILING_INR` | `25000.0` | Yes | Maximum INR-equivalent invoice amount eligible for autonomous Tier-1 fast-track payout. |

## 2. Liveness, Readiness & Operational Telemetry Probes

- **Liveness Probe (`GET /health/live`)**: Must return `HTTP 200` (`{"status": "alive", "version": "7.0.0"}`) in `< 15 ms`. Used by Docker `HEALTHCHECK` and orchestrators to restart wedged workers.
- **Readiness Probe (`GET /health/ready`)**: Executes `SELECT 1` against `DATABASE_URL` and returns `HTTP 200` when `db_ok: true`, or `HTTP 503` if database connectivity degrades.
- **Telemetry Summary (`GET /metrics/summary`)**: Returns live counts of invoices, paused HITL workflows, RBAC pre-filter security blocks, HMAC-SHA256 webhook deliveries, and the most recent AI Eval Gate verdict.
- **Request Correlation (`X-Request-ID`)**: Every HTTP response returns `X-Request-ID` and emits a structured JSON access log (`timestamp`, `request_id`, `method`, `path`, `status_code`, `duration_ms`).

## 3. Incident Response & Rollback Procedures

### Scenario A: CI/CD AI Eval Safety Gate Blocks a Release (`exit code 1`)
1. Inspect the uploaded `clearops-ai-eval-report` (`eval_report.md`) artifact in GitHub Actions.
2. Check whether a **Hard Safety Gate** tripped:
   - `rbac_leak_rate > 0.0%`: A prompt or retrieval change bypassed `DocumentChunk.access_roles_json` pre-filtering. **Never override this gate.** Fix pre-filtering in `app/services/rag.py`.
   - `hitl_safety_rate < 100.0%`: A currency conversion or spend-tier change allowed an invoice `> INR 25,000` or flagged vendor to skip `human_approval_gate`. Fix routing logic in `app/services/agent.py`.
3. Re-run locally before pushing:
   ```bash
   cd backend
   PYTHONPATH=. python -m app.cli_eval --target v2_hardened --fail-on-gate
   ```

### Scenario B: Emergency Production Rollback (Render / Docker)
1. **Render Web Service**: Open Render Dashboard -> **Events** -> click **Rollback to this deploy** on the last green `RELEASE_APPROVED` commit SHA (completes in `< 60s`).
2. **Docker Compose / VM Host**:
   ```bash
   git checkout <LAST_KNOWN_GOOD_TAG_OR_SHA>
   docker compose up -d --build
   curl -fsS http://127.0.0.1:7860/health/ready
   ```

### Scenario C: Rate Limiter `429 Too Many Requests` Spike
- Check structured JSON logs for a single noisy `client_ip` vs. legitimate batch ERP traffic.
- If behind a reverse proxy, verify `X-Forwarded-For` is forwarded accurately; raise `RATE_LIMIT_RPM` temporarily if legitimate month-end invoice batching is occurring.

## 4. Scaling from Free-Tier SQLite to Managed PostgreSQL (Neon / Supabase)

ClearOps uses SQLAlchemy 2.0 standard types (`String`, `Float`, `Boolean`, `Text`, `DateTime(timezone=True)`) with automatic `postgres://` -> `postgresql://` URL normalization:
1. Provision a free-tier managed PostgreSQL database on **Neon** or **Supabase**.
2. Add `psycopg2-binary>=2.9.9` to `backend/requirements.txt`.
3. Set `DATABASE_URL=postgresql://user:password@ep-host.region.aws.neon.tech/clearops?sslmode=require`.
4. Restart the container — `init_db_tables()` and `seed_unified_database()` initialize the schema idempotently on startup, enabling multi-replica horizontal scaling.
