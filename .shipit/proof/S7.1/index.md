# S7.1 visual proof

All images use an isolated throwaway PostgreSQL database filled by `seed.py` with four
synthetic users, one per role, and no patient data. App code: `e90c489` (the web nav and
messages changes; later commits on the branch touch only API tests and this folder).
Captured 2026-12-16 in the desktop app's browser pane: desktop shots at the pane's 800×600
size, the mobile shot at a 390×844 viewport. The round "N" in the corner is the Next.js dev
indicator, not part of the app.

To reproduce with a disposable database only:

1. Start local PostgreSQL (`make db-up`) and export `DATABASE_URL` for the local server.
2. In `apps/api`, seed. The script creates a new throwaway database, writes its URL to
   `s71_proof_db_url` in a private folder, `dentacircle-proof-<your user id>`, inside Python's
   temporary folder, and prints the path:

   ```bash
   PYTHONPATH=. uv run python ../../.shipit/proof/S7.1/seed.py
   ```

3. In the same `apps/api` terminal, start the API with that URL:

   ```bash
   DATABASE_URL="$(cat "$(uv run python -c 'import os, tempfile; print(os.path.join(tempfile.gettempdir(), f"dentacircle-proof-{os.getuid()}"))')/s71_proof_db_url")" COOKIE_SECURE=false uv run uvicorn dentacircle.main:app --port 18071 --no-access-log
   ```

4. In `apps/web`:

   ```bash
   API_BASE_URL=http://127.0.0.1:18071 pnpm dev --port 13071
   ```

5. Sign in with the synthetic accounts in `seed.py`.

| Image | Steps | Shows |
| --- | --- | --- |
| `01-nav-inventory-admin.png` | Sign in as `stock@x.test` (inventory_admin) | Sidebar has only Dashboard, Inventory and Status |
| `02-nav-receptionist.png` | Sign out, sign in as `reception@x.test` (receptionist) | Sidebar has every entry except Inventory |
| `03-nav-clinician-mobile.png` | Sign in as `clinician@x.test`, 390×844 viewport, tap "Open menu" | Mobile sheet lists all ten entries, Inventory included |
| `04-nav-clinic-admin.png` | Sign in as `admin@x.test` (clinic_admin) | Sidebar has all ten entries |
| `05-messages-inventory-admin.png` | As `stock@x.test`, open `/messages` directly | Server-rendered "You do not have access." The browser's network log showed no `/api/messages` or `/api/messaging/connection` request |
