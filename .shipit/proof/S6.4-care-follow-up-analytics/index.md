# S6.4 visual proof

All images use an isolated throwaway PostgreSQL database filled by `seed.py` with synthetic
records only. App code: `7c88cd5`. Captured 2026-12-13 (clinic day, Asia/Kolkata) in the
desktop app's browser pane: desktop shots at the pane's own 800×600 size, narrow shots at a
390×844 viewport.

`seed.py` builds care items and moves them through the real care services with chosen past
times. For follow-ups it creates one real follow-up per patient (which records an "opened"
step today), then appends extra follow-up steps on past days, including one follow-up that is
booked, returned and booked again, and one `follow_up_updated` step that must not count. The
sixth patient is made inactive: their steps still count, their planned item is not open care.

To reproduce with a disposable database only:

1. Start local PostgreSQL (`make db-up`, or any server at `127.0.0.1:5432` with the dev role).
2. In `apps/api`, seed. The script writes the database URL to `s64_proof_db_url` in a private folder,
   `dentacircle-proof-<your user id>`, inside Python's temporary folder, and prints the path:

   ```bash
   PYTHONPATH=. uv run python ../../.shipit/proof/S6.4-care-follow-up-analytics/seed.py
   ```

3. In the same `apps/api` terminal, start the API with that URL:

   ```bash
   DATABASE_URL="$(cat "$(uv run python -c 'import os, tempfile; print(os.path.join(tempfile.gettempdir(), f"dentacircle-proof-{os.getuid()}"))')/s64_proof_db_url")" COOKIE_SECURE=false uv run uvicorn dentacircle.main:app --port 18000 --no-access-log
   ```

4. In `apps/web`:

   ```bash
   API_BASE_URL=http://127.0.0.1:18000 pnpm dev --port 13000
   ```

5. Sign in with the synthetic account in `seed.py`.

| Image | Steps | Shows |
| --- | --- | --- |
| `01-daily-open-care.png` | Open `/analytics/care-follow-ups` | Default daily range (last 30 days), filters, link to appointment analytics, open care now (2 planned, 2 started, 3 patients; the inactive patient's item is excluded), definitions |
| `02-daily-summary-trend.png` | Scroll down | Period summary for all ten counts; `follow_up_updated` not counted; completed trend bars with exact counts |
| `03-daily-table.png` | Scroll to "Period details" | Daily table with zero days included |
| `04-week-trend.png` | Choose 2026-10-29 to 2026-12-10, Week, Apply | Weekly summary and trend; first week starts on Thursday 2026-10-29 |
| `05-week-table.png` | Scroll to the table | Clipped edge weeks 2026-10-29–11-01 and 2026-12-07–12-10; care columns |
| `06-week-table-follow-ups.png` | Scroll the table right | Follow-up columns; week of 2026-11-30 shows 2 bookings and 1 returned for the re-booked follow-up |
| `07-month.png` | Same range, Month | Months clipped to 2026-10-29–10-31, November, 2026-12-01–12-10; buckets sum to the summary |
| `08-narrow-top.png` | 390×844 viewport, weekly URL | Filters and open care wrap at narrow width |
| `09-narrow-trend.png` | Scroll down | Summary and labelled bars with counts at narrow width; table scrolls horizontally |
| `10-empty.png` | 2026-01-01 to 2026-01-03, Day | Empty copy and zeros; open care still shown as "now" |
| `11-invalid.png` | 2026-12-10 to 2026-01-01, Day | Validation feedback, no counts |
| `12-dashboard-links.png` | Open `/` | Dashboard shows both analytics links |
| `13-unavailable.png` | Run the API on port 18002 and `proxy.py` on 18000 (it returns 503 only for `/analytics/care-follow-ups`), open the weekly URL | Unavailable with Retry, no counts |
| `14-appointment-analytics-link.png` | With the same proxy, open `/analytics` | S6.3's page still loads while the care report fails, and links to the care page |

Dates in the steps match the capture day. Shift them relative to the current clinic day when
repeating later. The throwaway database was dropped after capture.
