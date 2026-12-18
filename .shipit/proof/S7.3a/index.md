# S7.3a visual proof

All images use an isolated throwaway PostgreSQL database filled by `seed.py` with synthetic
records only. Every audit row in it was written by the real API routes (patient register, edit
and deactivate; two bookings and one cancel; an inventory category, item, item edit and batch).
Captured 2026-12-16 (clinic day, Asia/Kolkata) in the desktop app's browser pane at 800×600.
The throwaway database was dropped after capture.

To reproduce with a disposable database only:

1. Start local PostgreSQL (`make db-up`, or any server at `127.0.0.1:5432` with the dev role).
2. In `apps/api`, seed. The script writes the database URL to `s73a_proof_db_url` in a private
   folder, `dentacircle-proof-<your user id>`, inside Python's temporary folder, and prints the path:

   ```bash
   PYTHONPATH=. uv run python ../../.shipit/proof/S7.3a/seed.py
   ```

3. In the same `apps/api` terminal, start the API with that URL (use the path the script printed):

   ```bash
   DATABASE_URL="$(cat <printed path>)" COOKIE_SECURE=false uv run uvicorn dentacircle.main:app --port 18300 --no-access-log
   ```

4. In `apps/web`:

   ```bash
   API_BASE_URL=http://127.0.0.1:18300 pnpm dev --port 13300
   ```

5. Sign in as `admin@x.test` (clinic_admin) or `desk@x.test` (receptionist); the password is in `seed.py`.

| Image | Steps | Shows |
| --- | --- | --- |
| `dashboard-admin-link.png` | As admin, open `/` and scroll to the footer | "Audit log" link beside the clinic name and role |
| `audit-list.png` | Click "Audit log" | Default last 7 days, newest first: inventory batch, item update (`low stock threshold`), item, category, appointment status change and creates; actor names; short record IDs |
| `audit-list-patients.png` | Scroll down | Patient status change, phone edit (field name only, no value) and creates |
| `audit-loading.png` | Choose Patient and Created, Apply | Loading state before rows arrive |
| `audit-filtered.png` | Same, once loaded | Three patient "Created" rows only |
| `audit-empty.png` | From 2026-01-01 to 2026-01-03, Apply | "No audit events in this range" |
| `audit-invalid.png` | From 2026-12-10 to 2026-01-01, Apply | Validation message, no table |
| `audit-no-access.png` | Sign in as `desk@x.test`, open `/audit` | Standard no-access state, not an empty table. The receptionist dashboard has no "Audit log" link (checked, not pictured) |

"Load more" is not pictured: the demo has 13 rows and a page holds 50. Vitest and the cursor
service test cover it.
