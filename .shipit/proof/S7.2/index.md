# S7.2 proof

All images come from the real app on synthetic data only: one clinic, one `clinic_admin`
account and one patient, created by `seed.py` in a throwaway PostgreSQL database that was
dropped afterwards. App code: `849513b`. Captured 2026-12-16 in the desktop app's browser
pane at 800×600 against `next dev`, so the Next dev indicator ("1 Issue") shows bottom left
after the forced error. A production build does not show it.

`proxy.py` sits between the web app and the API and breaks chosen requests while an empty
file named after the fault exists in its fault folder. It changes no product code.

## Reproduce

1. Start local PostgreSQL. In `apps/api`, seed (prints where the database URL was written and
   the patient page path):

   ```bash
   PYTHONPATH=. uv run python ../../.shipit/proof/S7.2/seed.py
   ```

2. Start the API on 18720 with that URL and `COOKIE_SECURE=false`, then the proxy and the web:

   ```bash
   python3 ../../.shipit/proof/S7.2/proxy.py http://127.0.0.1:18720 18721 <fault folder>
   ```

   ```bash
   API_BASE_URL=http://127.0.0.1:18721 pnpm dev --port 13720
   ```

3. Open `http://localhost:13720` (not `127.0.0.1`: Next 16 dev blocks its scripts on other
   origins) and sign in with the account in `seed.py`.

## Images

| Image | Steps | Shows |
| --- | --- | --- |
| `01-page-error-in-shell.png` | Create `reminders-bad-date`, open `/reminders` | The reminders page throws while rendering (a reminder date it cannot read). The new `(app)/error.tsx` shows fixed copy and "Try again" inside the app shell; header and navigation stay usable. No error text or digest is shown. |
| `02-try-again-recovers.png` | Delete `reminders-bad-date`, click "Try again" | The page renders normally without a full reload, so `router.refresh()` plus `reset()` re-ran the server component. |
| `03-loading-skeleton.png` | Create `slow-patients`, click Patients in the nav | The neutral loading skeleton (heading bar and one block) inside the shell while the list loads. |
| `04-status-timeout.png` | Delete `slow-patients`, create `hang-status`, open the patient page, click "Mark inactive", wait over 5 s | The status request timed out: "Could not reach the server.", the button is enabled again, and the status still reads Active. |

## Sample requests and responses

`samples.md`, written by `python3 samples.py http://127.0.0.1:18720` against the same seeded
API: unknown field on login and patient create, a 255-character login email, a 201-character
`q` on both search routes, and the analytics bare 422. No response echoes the submitted value.
