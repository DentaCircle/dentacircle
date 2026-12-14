# S6.3 visual proof

All images use an isolated throwaway PostgreSQL database populated by `seed.py` with synthetic records. App code: `af32a29` (now `b7dee7d` after the 2026-12-09 rebase; the later tidy does not change the rendered HTML).

To reproduce with a disposable database only:

1. Start the local PostgreSQL container (`make db-up`).
2. In a terminal in `apps/api`, seed the database. The script writes the database URL to
   `s63_proof_db_url` in a private folder, `dentacircle-proof-<your user id>`, inside Python's
   temporary folder (`tempfile.gettempdir()`), and prints the path:

   ```bash
   PYTHONPATH=. uv run python ../../.shipit/proof/S6.3-appointment-analytics/seed.py
   ```

3. In the same `apps/api` terminal, start the API with that URL:

   ```bash
   DATABASE_URL="$(cat "$(uv run python -c 'import os, tempfile; print(os.path.join(tempfile.gettempdir(), f"dentacircle-proof-{os.getuid()}"))')/s63_proof_db_url")" COOKIE_SECURE=false uv run uvicorn dentacircle.main:app --port 18000 --no-access-log
   ```

4. In a second terminal in `apps/web`, start the web app:

   ```bash
   API_BASE_URL=http://127.0.0.1:18000 pnpm dev --port 13000
   ```

5. Sign in with the synthetic account in `seed.py`.

- `01-daily.png`: open `/analytics`; default daily report shows all six current outcomes and new/returning counts.
- `02-week.png` and `03-week-table.png`: choose 2026-10-29 to 2026-11-14 and Week; scroll to the table to see clipped edge weeks and all metrics.
- `04-month.png`: keep that range and select Month; the two months are clipped to the range.
- `05-narrow.png` and `06-narrow-detail.png`: use a 390 CSS-pixel viewport and scroll through the report; the table scrolls horizontally.
- `07-empty.png`: select 2026-01-01 to 2026-01-03 and Day.
- `08-invalid.png`: select 2026-11-14 to 2026-01-01 and Day.
- `09-unavailable.png`: run the API on port 18002 and `proxy.py` on 18000; it returns 503 only for analytics while forwarding the synthetic session check. Open the weekly URL to see the retry state.

The captured dates match the synthetic clock at capture time. Change them relative to the current clinic day when repeating later.
