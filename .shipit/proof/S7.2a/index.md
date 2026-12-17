# S7.2a proof

All images come from the real app on synthetic data only, created by `seed.py` in a throwaway
PostgreSQL database that was dropped afterwards: four follow-ups and two recalls due today, each
for its own synthetic patient. App code: `6f64b34`. Captured 2026-12-16 in the desktop app's
browser pane at 800×600 against `next dev`, signed in as the `clinic_admin` and `clinician`
account in `seed.py`.

The inactive-patient and already-changed answers are real server answers. While the queue
showed the stale row, the patient was made inactive, or the row marked contacted, through the
API with curl. Only the hung request (04, 05) and the 403 (06) come from `proxy.py`, which sits
between the web app and the API and changes no product code.

## Reproduce

1. Start local PostgreSQL. In `apps/api`:

   ```bash
   PYTHONPATH=. uv run python ../../.shipit/proof/S7.2a/seed.py
   ```

2. Start the API on 18730 with the printed database URL and `COOKIE_SECURE=false`, then:

   ```bash
   python3 ../../.shipit/proof/S7.2a/proxy.py http://127.0.0.1:18730 18731 <fault folder>
   ```

   ```bash
   API_BASE_URL=http://127.0.0.1:18731 pnpm dev --port 13730
   ```

3. Open `http://localhost:13730` and sign in.

## Images

| Image | Steps | Shows |
| --- | --- | --- |
| `01-follow-up-contacted.png` | `/follow-ups?view=all&page=1`, Mark contacted on Synthetic Ada | "Marked contacted." in the same All open view; Ada now reads Contacted |
| `02-follow-up-inactive-patient.png` | Make Synthetic Ben inactive through the API, then click his stale Mark contacted | "This patient is inactive." in place, no navigation, button enabled again. Before this slice the follow-up button sent staff back with "already changed" |
| `03-follow-up-already-changed.png` | Mark Synthetic Cy contacted through the API, then click her stale button | 409 `invalid_status` returns to All open with "This follow-up has already changed." |
| `04-follow-up-pending.png` | Create `hang-contacted`, click Mark contacted on Synthetic Dee | The button is disabled while the request is pending |
| `05-follow-up-timeout.png` | Wait over 5 s | "Could not reach the server.", button enabled for a deliberate retry |
| `06-follow-up-retry-access-denied.png` | Delete `hang-contacted`, create `forbid-contacted`, click again | The retry sends one request; the 403 shows "You do not have access." |
| `07-recall-contacted.png` | Delete `forbid-contacted`, `/recalls?view=all&page=1`, Mark contacted on Synthetic Eve | "Marked contacted." in the same All open recall view |
| `08-recall-already-changed.png` | Mark Synthetic Fay's recall contacted through the API, then click her stale button | "This recall has already changed." in the same view |
