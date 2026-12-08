# S6.3 visual proof

All images use an isolated throwaway PostgreSQL database populated by `seed.py` with synthetic records. App code: `af32a29` (now `b7dee7d` after the 2026-12-09 rebase; the later tidy does not change the rendered HTML).

To reproduce, start the local PostgreSQL container, then from `apps/api` run `PYTHONPATH=. uv run python ../../.shipit/proof/S6.3-appointment-analytics/seed.py`. The generated database URL is written to `/private/tmp/s63_proof_db_url`. Run the API with `DATABASE_URL="$(cat /private/tmp/s63_proof_db_url)" COOKIE_SECURE=false uv run uvicorn dentacircle.main:app --port 18000 --no-access-log` and the web app with `API_BASE_URL=http://127.0.0.1:18000 pnpm dev --port 13000`. Sign in with the synthetic account in `seed.py`. Use a disposable database only.

- `01-daily.png`: open `/analytics`; default daily report shows all six current outcomes and new/returning counts.
- `02-week.png` and `03-week-table.png`: choose 2026-10-29 to 2026-11-14 and Week; scroll to the table to see clipped edge weeks and all metrics.
- `04-month.png`: keep that range and select Month; the two months are clipped to the range.
- `05-narrow.png` and `06-narrow-detail.png`: use a 390 CSS-pixel viewport and scroll through the report; the table scrolls horizontally.
- `07-empty.png`: select 2026-01-01 to 2026-01-03 and Day.
- `08-invalid.png`: select 2026-11-14 to 2026-01-01 and Day.
- `09-unavailable.png`: run the API on port 18002 and `proxy.py` on 18000; it returns 503 only for analytics while forwarding the synthetic session check. Open the weekly URL to see the retry state.

The captured dates match the synthetic clock at capture time. Change them relative to the current clinic day when repeating later.
